# This adapter calls the locked upstream methods on invented inputs.
import BeforeIT as Bit
using Random
using TOML

@assert VERSION == v"1.10.11"
@assert pkgversion(Bit) == v"0.6.0"

struct FixtureFirms{T} <: Bit.AbstractFirms
    columns::T
end
Base.getproperty(firms::FixtureFirms, key::Symbol) = getproperty(getfield(firms, :columns), key)

struct FixtureModel{F,W,A,P} <: Bit.AbstractModel
    firms::F
    w_act::W
    agg::A
    prop::P
end

const COLUMNS = (
    "quarter", "firm_id", "employment_open", "capital_open", "materials_open", "inventory_open",
    "price_open", "expected_demand", "desired_workers", "desired_investment", "desired_materials",
    "posted_price", "employment", "hires",
    "separations", "unemployed", "wage", "binding", "output", "sales", "transaction_price",
    "capital_close", "materials_close", "inventory_close",
)

function physical_binding(target, labour, capital, materials)
    capacities = (target, labour, capital, materials)
    names = ("demand", "labour", "capital", "materials")
    limit = minimum(capacities)
    return join((name for (name, value) in zip(names, capacities)
                 if abs(value - limit) <= 1e-10 + 1e-9 * abs(limit)), "+")
end

function run_fixture(filename)
    inputs = TOML.parsefile(filename)
    initial = inputs["firms"]
    quarters = inputs["quarters"]
    Random.seed!(inputs["seed"])
    n = length(initial)
    column(key) = Bit.typeFloat[row[key] for row in initial]
    zeros_float() = zeros(Bit.typeFloat, n)
    firms = FixtureFirms((
        G_i=Bit.typeInt[row["sector"] for row in initial],
        N_i=Bit.typeInt[row["employment"] for row in initial],
        alpha_bar_i=column("base_productivity"), kappa_i=column("capital_productivity"),
        beta_i=column("material_productivity"), w_bar_i=column("base_wage"),
        delta_i=column("depreciation"), P_i=column("price"), K_i=column("capital"),
        M_i=column("materials"), S_i=column("inventory"),
        Q_d_i=zeros_float(), Q_s_i=zeros_float(), I_d_i=zeros_float(), DM_d_i=zeros_float(),
        N_d_i=zeros(Bit.typeInt, n), Pi_i=zeros_float(), Pi_e_i=zeros_float(),
        D_i=zeros_float(), L_i=zeros_float(), DL_d_i=zeros_float(), K_e_i=zeros_float(),
        L_e_i=zeros_float(), w_i=zeros_float(), Y_i=zeros_float(), Q_i=zeros_float(),
        I_i=zeros_float(), DM_i=zeros_float(), DS_i=zeros_float(),
    ))
    occupations = Bit.typeInt[]
    for (i, employed) in enumerate(firms.N_i)
        append!(occupations, fill(Bit.typeInt(i), employed))
    end
    append!(occupations, zeros(Bit.typeInt, inputs["workers"] - length(occupations)))
    workers = (O_h=occupations,)
    # Financial state is inert here. It supplies arguments to the full upstream planning call.
    props = (tau_SIF=inputs["payroll_tax"], a_sg=permutedims(hcat(inputs["technology"]["input_shares"]...)),
             tau_FIRM=0.0, theta=0.0, theta_DIV=0.0)

    println(join(COLUMNS, ","))
    for row in quarters
        aggregates = (gamma_e=row["expected_growth"], pi_e=row["expected_inflation"],
                      P_bar_HH=row["household_price_index"], P_bar_CF=row["capital_price_index"],
                      P_bar_g=Bit.typeFloat.(row["sector_prices"]))
        model = FixtureModel(firms, workers, aggregates, props)
        opening = (copy(firms.N_i), copy(firms.K_i), copy(firms.M_i), copy(firms.S_i), copy(firms.P_i))
        previous_occupations = copy(occupations)
        firms.Q_d_i .= row["prior_demand"]

        Bit.set_firms_expectations_and_decisions!(model)
        Bit.search_and_matching_labour!(model)
        Bit.set_firms_wages!(model)
        Bit.set_firms_production!(model)

        firms.Q_i .= row["sales"]
        firms.DM_i .= row["materials_delivered"]
        firms.I_i .= row["capital_delivered"]
        Bit.set_firms_stocks!(model)

        unemployed = count(iszero, occupations)
        for (i, firm) in enumerate(initial)
            before, capital, materials, inventory, price = (col[i] for col in opening)
            employment = count(==(i), occupations)
            @assert employment == firms.N_i[i]
            hires = count(h -> occupations[h] == i && previous_occupations[h] != i,
                          eachindex(occupations))
            separations = count(h -> occupations[h] != i && previous_occupations[h] == i,
                                eachindex(occupations))
            target = firms.Q_s_i[i]
            binding = physical_binding(target, 1.5 * firms.alpha_bar_i[i] * employment,
                                       capital * firms.kappa_i[i], materials * firms.beta_i[i])
            sold = firms.Q_i[i]
            transaction_price = sold > 0 ? firms.P_i[i] : ""
            values = (row["quarter"], firm["firm_id"], before, capital, materials, inventory,
                      price, target, firms.N_d_i[i], firms.I_d_i[i], firms.DM_d_i[i],
                      firms.P_i[i], employment, hires,
                      separations, unemployed, firms.w_i[i], binding, firms.Y_i[i], sold,
                      transaction_price, firms.K_i[i], firms.M_i[i], firms.S_i[i])
            println(join(values, ","))
        end
    end
end

run_fixture(only(ARGS))

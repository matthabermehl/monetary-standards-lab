import BeforeIT as Bit
using LinearAlgebra: BLAS
using Random: seed!

@assert VERSION == v"1.10.11"
@assert pkgversion(Bit) == v"0.6.0"
@assert Bit.typeFloat == Float64
@assert Threads.nthreads() == 1
BLAS.set_num_threads(1)

seed!(1729)
input = deepcopy(Bit.ITALY2010Q1)
model = Bit.Model(input.parameters, input.initial_conditions)
@assert model.prop.H == 29916
@assert length(model.data.real_gdp) == 1

for quarter in 1:50
    Bit.run!(model, 1; parallel = false)
    data = model.data
    t = quarter + 1
    @assert length(data.real_gdp) == t

    accounts = (
        quarter = quarter,
        nominal_gdp = data.nominal_gdp[t],
        nominal_household_consumption = data.nominal_household_consumption[t],
        nominal_government_consumption = data.nominal_government_consumption[t],
        nominal_capitalformation = data.nominal_capitalformation[t],
        nominal_exports = data.nominal_exports[t],
        nominal_imports = data.nominal_imports[t],
        real_gdp = data.real_gdp[t],
        real_household_consumption = data.real_household_consumption[t],
        real_government_consumption = data.real_government_consumption[t],
        real_capitalformation = data.real_capitalformation[t],
        real_exports = data.real_exports[t],
        real_imports = data.real_imports[t],
        nominal_gva = data.nominal_gva[t],
        compensation_employees = data.compensation_employees[t],
        operating_surplus = data.operating_surplus[t],
        taxes_production = data.taxes_production[t],
        central_bank_equity = model.cb.E_CB,
        foreign_deposits = model.rotw.D_RoW,
        government_debt = model.gov.L_G,
        bank_position = model.bank.D_k,
        firm_deposits = sum(model.firms.D_i),
        household_deposits = sum(model.w_act.D_h) + sum(model.w_inact.D_h) +
            sum(model.firms.D_h) + model.bank.D_h,
        bank_equity = sum(model.bank.E_k),
        firm_loans = sum(model.firms.L_i),
    )
    quarter == 1 && println(join(keys(accounts), ","))
    println(join(values(accounts), ","))
end

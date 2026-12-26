import BeforeIT as Bit
using LinearAlgebra: BLAS
using MAT: matread
using Test

@assert VERSION == v"1.10.11"
@assert pkgversion(Bit) == v"0.6.0"
@assert Bit.typeFloat == Float64
@assert Threads.nthreads() == 1
BLAS.set_num_threads(1)

# Upstream's deterministic method replacements are isolated to this process.
deterministic = joinpath(pkgdir(Bit), "test", "deterministic")
include(joinpath(deterministic, "make_model_deterministic.jl"))
result = include(joinpath(deterministic, "deterministic_ouput_t1_t5.jl"))
passes, fails, errors, broken, child_passes, child_fails, child_errors, child_broken, _ =
    Test.get_test_counts(result)
@assert passes + child_passes == 54
@assert fails + errors + broken + child_fails + child_errors + child_broken == 0
println("Austria t1 and t5 passed ", passes + child_passes, " MATLAB comparisons")

# Register Vanguard formal verification and quality-gate CTest targets.
function(vanguard_register_gates)
    cmake_parse_arguments(
        VG
        "ENABLE_DAG;ENABLE_TEST_MATRIX;ENABLE_COMMIT_REPORT;ENABLE_CODE_STANDARDS"
        "VANGUARD_DIR;CONFIG"
        ""
        ${ARGN}
    )

    if(NOT VG_VANGUARD_DIR)
        set(VG_VANGUARD_DIR "${CMAKE_CURRENT_LIST_DIR}/..")
    endif()
    if(NOT VG_CONFIG)
        set(VG_CONFIG "${CMAKE_SOURCE_DIR}/vanguard.toml")
    endif()

    set(_VG_CLI "${VG_VANGUARD_DIR}/vanguard.py")

    add_test(
        NAME webkit_format_check
        COMMAND "${Python3_EXECUTABLE}" "${_VG_CLI}" format "${CMAKE_SOURCE_DIR}" --config "${VG_CONFIG}"
    )

    add_test(
        NAME doxygen_coverage_check
        COMMAND "${Python3_EXECUTABLE}" "${_VG_CLI}" doxygen "${CMAKE_SOURCE_DIR}" "${CMAKE_BINARY_DIR}" --config "${VG_CONFIG}"
    )

    add_test(
        NAME ste100_style_check
        COMMAND "${Python3_EXECUTABLE}" "${_VG_CLI}" ste100 "${CMAKE_SOURCE_DIR}" "${CMAKE_BINARY_DIR}" --config "${VG_CONFIG}"
    )
    set_property(TEST ste100_style_check APPEND PROPERTY DEPENDS doxygen_coverage_check)

    add_custom_target(
        verify_all
        COMMAND "${Python3_EXECUTABLE}" "${_VG_CLI}" sysml-verify "${CMAKE_SOURCE_DIR}" "${CMAKE_BINARY_DIR}" --config "${VG_CONFIG}"
        COMMENT "Running Vanguard SysML v2 validation and formal verification proofs"
        VERBATIM
    )

    add_test(
        NAME host_coverage_check
        COMMAND "${Python3_EXECUTABLE}" "${_VG_CLI}" coverage "${CMAKE_SOURCE_DIR}" "${CMAKE_BINARY_DIR}" --config "${VG_CONFIG}"
    )

    set(_VG_SYSML_VERIFY_ARGS)
    if(VG_ENABLE_TEST_MATRIX)
        list(APPEND _VG_SYSML_VERIFY_ARGS "--reuse-verified-matrix")
    endif()

    add_test(
        NAME sysml_verify
        COMMAND "${Python3_EXECUTABLE}" "${_VG_CLI}" sysml-verify "${CMAKE_SOURCE_DIR}" "${CMAKE_BINARY_DIR}" --config "${VG_CONFIG}" ${_VG_SYSML_VERIFY_ARGS}
    )
    set_property(TEST sysml_verify APPEND PROPERTY DEPENDS doxygen_coverage_check)

    add_test(
        NAME host_sanitisers_and_fuzz_check
        COMMAND "${Python3_EXECUTABLE}" "${_VG_CLI}" sanitisers "${CMAKE_SOURCE_DIR}" "${CMAKE_BINARY_DIR}" --config "${VG_CONFIG}"
    )

    if(VG_ENABLE_DAG)
        add_test(
            NAME module_dag_check
            COMMAND "${Python3_EXECUTABLE}" "${_VG_CLI}" dag "${CMAKE_SOURCE_DIR}" --config "${VG_CONFIG}"
        )
    endif()

    if(VG_ENABLE_TEST_MATRIX)
        add_test(
            NAME test_matrix_check
            COMMAND "${Python3_EXECUTABLE}" "${_VG_CLI}" test-matrix "${CMAKE_SOURCE_DIR}" "${CMAKE_BINARY_DIR}" --config "${VG_CONFIG}"
        )
        set_property(TEST sysml_verify APPEND PROPERTY DEPENDS test_matrix_check)
    endif()

    if(VG_ENABLE_COMMIT_REPORT)
        add_test(
            NAME commit_report_check
            COMMAND "${Python3_EXECUTABLE}" "${_VG_CLI}" commit-report "${CMAKE_SOURCE_DIR}" --rev HEAD --config "${VG_CONFIG}"
        )
    endif()

    if(VG_ENABLE_CODE_STANDARDS)
        add_test(
            NAME code_standards_check
            COMMAND "${Python3_EXECUTABLE}" "${_VG_CLI}" code-standards "${CMAKE_SOURCE_DIR}" "${CMAKE_BINARY_DIR}" --config "${VG_CONFIG}"
        )
    endif()
endfunction()

# Opt-in profile for projects with requirement usages and compiled GoogleTest suites.
function(vanguard_register_gtest)
    cmake_parse_arguments(VG "TRACE_ALL;FORMAL" "SOURCE_LIST;DEMO" "TARGETS;SYSML_HINTS" ${ARGN})
    set(root "${CMAKE_CURRENT_FUNCTION_LIST_DIR}/..")
    set(cli "${Python3_EXECUTABLE}" -B "${root}/vanguard.py")
    set(trace_command ${cli} gtest-trace "${PROJECT_SOURCE_DIR}")
    if(VG_TARGETS)
        foreach(target IN LISTS VG_TARGETS)
            list(APPEND trace_command "$<TARGET_FILE:${target}>")
        endforeach()
        if(VG_TRACE_ALL)
            set(default_build ALL)
        endif()
        add_custom_target(trace ${default_build} COMMAND ${trace_command} DEPENDS ${VG_TARGETS} VERBATIM)
        add_test(NAME Design.Traceability COMMAND ${trace_command})
        add_test(NAME Design.Contracts COMMAND "${Python3_EXECUTABLE}" -B -m unittest test_vanguard.TraceTests
            WORKING_DIRECTORY "${root}/tests")
    endif()
    if(VG_DEMO)
        add_test(NAME Demo.SuiteIsolation COMMAND ${cli} gtest-trace "${PROJECT_SOURCE_DIR}"
            --isolated "$<TARGET_FILE:${VG_DEMO}>")
        set_tests_properties(Demo.SuiteIsolation PROPERTIES LABELS demo)
    endif()
    set(model_dirs "${PROJECT_SOURCE_DIR}/model")
    if(VG_FORMAL)
        list(APPEND model_dirs "${root}/sysml")
        set(formal_command ${cli} sysml-verify "${PROJECT_SOURCE_DIR}" "${PROJECT_BINARY_DIR}")
        add_custom_target(verify_all COMMAND ${formal_command} VERBATIM)
        if(TARGET trace)
            add_dependencies(verify_all trace)
        endif()
        if(BUILD_TESTING)
            add_test(NAME sysml_verify COMMAND ${formal_command})
        endif()
    endif()
    if(BUILD_TESTING)
        find_program(SYSML sysml HINTS "${PROJECT_SOURCE_DIR}/build/model-tools/bin" ${VG_SYSML_HINTS})
        if(SYSML)
            add_test(NAME Design.Syntax COMMAND "${SYSML}" check ${model_dirs})
            add_test(NAME Design.Requirements COMMAND "${SYSML}" validate
                --profile sysml-2.0-requirements-structure-v1 ${model_dirs})
        endif()
    endif()
    find_program(CLANG_FORMAT clang-format)
    if(CLANG_FORMAT AND VG_SOURCE_LIST)
        add_custom_target(check-format COMMAND ${cli} format "${PROJECT_SOURCE_DIR}"
            --formatter "${CLANG_FORMAT}" --file-list "${VG_SOURCE_LIST}" VERBATIM)
    endif()
endfunction()

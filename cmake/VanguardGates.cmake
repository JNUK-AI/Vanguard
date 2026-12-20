# Register Vanguard formal verification and quality-gate CTest targets.
function(vanguard_register_gates)
    cmake_parse_arguments(
        VG
        "ENABLE_DAG"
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

    add_test(
        NAME sysml_verify
        COMMAND "${Python3_EXECUTABLE}" "${_VG_CLI}" sysml-verify "${CMAKE_SOURCE_DIR}" "${CMAKE_BINARY_DIR}" --config "${VG_CONFIG}"
    )

    add_test(
        NAME host_sanitizers_and_fuzz_check
        COMMAND "${Python3_EXECUTABLE}" "${_VG_CLI}" sanitizers "${CMAKE_SOURCE_DIR}" "${CMAKE_BINARY_DIR}" --config "${VG_CONFIG}"
    )

    if(VG_ENABLE_DAG)
        add_test(
            NAME module_dag_check
            COMMAND "${Python3_EXECUTABLE}" "${_VG_CLI}" dag "${CMAKE_SOURCE_DIR}" --config "${VG_CONFIG}"
        )
    endif()
endfunction()

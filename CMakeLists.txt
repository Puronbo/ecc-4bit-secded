cmake_minimum_required(VERSION 3.15)
project(ecc VERSION 1.2.0 LANGUAGES C)

include(GNUInstallDirs)

option(ECC_BUILD_TESTS "Build the test programs" ON)
option(ECC_BUILD_CLI "Build the command-line tool" ON)

add_library(ecc src/ecc.c)
add_library(ecc::ecc ALIAS ecc)
target_include_directories(ecc PUBLIC
    $<BUILD_INTERFACE:${CMAKE_CURRENT_SOURCE_DIR}/include>
    $<INSTALL_INTERFACE:${CMAKE_INSTALL_INCLUDEDIR}>)
target_compile_features(ecc PUBLIC c_std_11)
set_target_properties(ecc PROPERTIES
    C_STANDARD 11
    C_STANDARD_REQUIRED YES
    C_EXTENSIONS NO)

if(ECC_BUILD_CLI)
    add_executable(ecc_cli src/ecc_cli.c)
    target_link_libraries(ecc_cli PRIVATE ecc)
    set_target_properties(ecc_cli PROPERTIES OUTPUT_NAME ecc)
endif()

if(ECC_BUILD_TESTS)
    enable_testing()

    add_executable(test_ecc tests/test_ecc.c)
    target_link_libraries(test_ecc PRIVATE ecc)
    add_test(NAME test_ecc COMMAND test_ecc)

    add_executable(fuzz_ecc tests/fuzz_ecc.c)
    target_link_libraries(fuzz_ecc PRIVATE ecc)
    add_test(NAME fuzz_ecc COMMAND fuzz_ecc)

    if(ECC_BUILD_CLI AND UNIX)
        add_test(NAME test_cli
            COMMAND ${CMAKE_COMMAND} -E env ECC=$<TARGET_FILE:ecc_cli>
            sh ${CMAKE_CURRENT_SOURCE_DIR}/tests/test_cli.sh)
    endif()
endif()

install(TARGETS ecc EXPORT eccTargets
    ARCHIVE DESTINATION ${CMAKE_INSTALL_LIBDIR}
    LIBRARY DESTINATION ${CMAKE_INSTALL_LIBDIR}
    RUNTIME DESTINATION ${CMAKE_INSTALL_BINDIR})

if(ECC_BUILD_CLI)
    install(TARGETS ecc_cli RUNTIME DESTINATION ${CMAKE_INSTALL_BINDIR})
endif()

install(FILES include/ecc.h DESTINATION ${CMAKE_INSTALL_INCLUDEDIR})
install(EXPORT eccTargets
    NAMESPACE ecc::
    DESTINATION ${CMAKE_INSTALL_LIBDIR}/cmake/ecc)

include(CMakePackageConfigHelpers)
configure_package_config_file(
    ${CMAKE_CURRENT_SOURCE_DIR}/cmake/eccConfig.cmake.in
    ${CMAKE_CURRENT_BINARY_DIR}/eccConfig.cmake
    INSTALL_DESTINATION ${CMAKE_INSTALL_LIBDIR}/cmake/ecc)
write_basic_package_version_file(
    ${CMAKE_CURRENT_BINARY_DIR}/eccConfigVersion.cmake
    VERSION ${PROJECT_VERSION}
    COMPATIBILITY SameMajorVersion)
install(FILES
    ${CMAKE_CURRENT_BINARY_DIR}/eccConfig.cmake
    ${CMAKE_CURRENT_BINARY_DIR}/eccConfigVersion.cmake
    DESTINATION ${CMAKE_INSTALL_LIBDIR}/cmake/ecc)

configure_file(${CMAKE_CURRENT_SOURCE_DIR}/ecc.pc.in
    ${CMAKE_CURRENT_BINARY_DIR}/ecc.pc @ONLY)
install(FILES ${CMAKE_CURRENT_BINARY_DIR}/ecc.pc
    DESTINATION ${CMAKE_INSTALL_LIBDIR}/pkgconfig)

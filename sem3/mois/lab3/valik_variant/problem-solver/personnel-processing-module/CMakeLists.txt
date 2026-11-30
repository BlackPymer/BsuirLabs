file(GLOB SOURCES CONFIGURE_DEPENDS
    "*.cpp" "*.hpp"
    "agent/*.cpp" "agent/*.hpp"
    "keynodes/*.hpp"
)

add_library(personnel-processing-module SHARED ${SOURCES})

target_link_libraries(personnel-processing-module
    LINK_PUBLIC sc-machine::sc-memory
)

target_include_directories(personnel-processing-module
    PRIVATE ${CMAKE_CURRENT_SOURCE_DIR}
)

set_target_properties(personnel-processing-module
    PROPERTIES LIBRARY_OUTPUT_DIRECTORY ${SC_EXTENSIONS_DIRECTORY}
)

if(SC_BUILD_TESTS)
    file(GLOB TEST_SOURCES CONFIGURE_DEPENDS
        "test/*.cpp"
    )

    add_executable(personnel-processing-module-tests ${TEST_SOURCES})

    target_link_libraries(personnel-processing-module-tests
        LINK_PRIVATE GTest::gtest_main
        LINK_PRIVATE personnel-processing-module
    )

    target_include_directories(personnel-processing-module-tests
        PRIVATE ${CMAKE_CURRENT_SOURCE_DIR}
    )

    gtest_discover_tests(personnel-processing-module-tests
        WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}/test
    )
endif()

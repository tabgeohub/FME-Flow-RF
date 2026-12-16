
*** Settings ***
Documentation    FME Flow Repository Diagnostics
Library          ../libraries/FMEFlowLibrary.py

Suite Setup       Connect To FME Flow
Suite Teardown    Disconnect From FME Flow

*** Test Cases ***
TC01 - Check Repository Permissions
    ${results}=    Check Repository API Permissions
    ...    RobotFramework_E2E_Test

    Log To Console    ${\n}Repository diagnostics:

    FOR    ${name}    ${result}    IN    &{results}
        Log To Console    ${name}: HTTP ${result}[status]
        Log    ${result}
    END

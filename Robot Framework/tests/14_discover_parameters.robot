
*** Settings ***
Documentation    Discover FME Server Web Connection Parameters
Library          ../libraries/FMEConnectionWorkspaceLibrary.py

Suite Setup       Connect To FME Flow
Suite Teardown    Disconnect From FME Flow

*** Test Cases ***
TC14 - Discover Connection Parameters
    ${result}=    Discover FME Server Connection Parameters

    Log To Console    ${\n}Service: ${result}[service]
    Log To Console    Category: ${result}[category]

    FOR    ${parameter}    IN    @{result}[parameters]
        Log To Console    ${parameter}
    END

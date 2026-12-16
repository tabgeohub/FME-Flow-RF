
*** Settings ***
Documentation    Discover available FME Flow connections
Library    ../libraries/FMEConnectionWorkspaceLibrary.py

Suite Setup       Connect To FME Flow 
Suite Teardown    Disconnect From FME Flow

*** Test Cases ***
TC05 - List Available Connections
    ${connections}=    List Available FME Connections

    Log To Console    ${\n}Available connections:

    FOR    ${connection}    IN    @{connections}
        Log To Console    ${connection}[name] - ${connection}[category] - ${connection}[type]
    END

    ${count}=    Get Length    ${connections}
    Log To Console    Total connections in response: ${count}

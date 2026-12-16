
*** Settings ***
Documentation    Update FME Flow web connection
Library    ../libraries/FMEConnectionWorkspaceLibrary.py

Suite Setup       Connect To FME Flow
Suite Teardown    Disconnect From FME Flow

*** Test Cases ***
TC09 - Update FME Web Connection
    [Documentation]    Update RF_FME_CONNECTION credentials.

    ${result}=    Update FME Flow Web Connection

    Should Be True    ${result}[updated]

    Log To Console    Connection: ${result}[name]
    Log To Console    HTTP: ${result}[http_status]


*** Settings ***
Documentation    Create FME Flow web connection
Library          ../libraries/FMEConnectionWorkspaceLibrary.py

Suite Setup       Connect To FME Flow
Suite Teardown    Disconnect From FME Flow

*** Test Cases ***
TC06 - Create FME Web Connection
    ${result}=    Create FME Server Connection

    Should Be True    ${result}[created]

    Log To Console    Connection: ${result}[name]
    Log To Console    HTTP: ${result}[http_status]

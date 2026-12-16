
*** Settings ***
Documentation    FME Flow Token Connection Testing
Library          ../libraries/FMEConnectionWorkspaceLibrary.py

Suite Setup       Prepare Token Connection
Suite Teardown    Disconnect From FME Flow

*** Keywords ***
Prepare Token Connection
    Connect To FME Flow
    ${result}=    Create FME Flow API Token
    Should Be True    ${result}[created]
    Log To Console    New API token generated

*** Test Cases ***
TC12 - Create FME Token Connection
    ${result}=    Create FME Token Web Connection

    Should Be True    ${result}[created]
    Should Be Equal    ${result}[category]    token

    Log To Console    Connection: ${result}[name]
    Log To Console    HTTP: ${result}[http_status]
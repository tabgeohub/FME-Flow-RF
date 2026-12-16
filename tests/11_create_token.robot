
*** Settings ***
Documentation    FME Flow API Token Creation
Library          ../libraries/FMEConnectionWorkspaceLibrary.py

Suite Setup       Connect To FME Flow
Suite Teardown    Disconnect From FME Flow

*** Test Cases ***
TC11 - Create FME Flow API Token
    [Documentation]    Create a token for FME Flow E2E testing.

    ${result}=    Create FME Flow API Token

    Should Be True    ${result}[created]

    Log To Console    Token: ${result}[name]
    Log To Console    HTTP: ${result}[http_status]
    Log To Console    Expires: ${result}[expiration]

    Log    API token creation successful

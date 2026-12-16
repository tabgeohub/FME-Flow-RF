
*** Settings ***
Library    ../libraries/FMEConnectionWorkspaceLibrary.py
Suite Setup       Connect To FME Flow
Suite Teardown    Disconnect From FME Flow

*** Test Cases ***
TC10 - Verify Saved Connection Configuration
    ${result}=    Verify Saved FME Connection Configuration

    Log To Console    ${result}

    Should Be True    ${result}[username_matches]
    Should Be Equal    ${result}[authentication_method]    basic

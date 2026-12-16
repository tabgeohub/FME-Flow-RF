
*** Settings ***
Documentation    FME Flow Web Connection Tests
Library    ../libraries/FMEConnectionWorkspaceLibrary.py

Suite Setup       Connect To FME Flow 
Suite Teardown    Disconnect From FME Flow

*** Variables ***
${CONNECTION_NAME}    RF_FME_CONNECTION

*** Test Cases ***
TC05 - Verify Web Connection Access
    [Documentation]    Check that the SVC can access the web connection.

    ${result}=    Inspect FME Web Connections
    ...    ${CONNECTION_NAME}

    Should Be True    ${result}[found]

    Log To Console    Connection found: ${result}[name]
    Log To Console    Category: ${result}[category]
    Log To Console    Type: ${result}[type]

    Log    Connection visibility verified

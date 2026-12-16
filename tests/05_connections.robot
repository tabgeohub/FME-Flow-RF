
*** Settings ***
Documentation    FME Flow Connection Tests
Library          ../libraries/FMEFlowLibrary.py

Suite Setup       Connect To FME Flow
Suite Teardown    Disconnect From FME Flow

*** Test Cases ***
TC06 - Verify Connection API Access
    [Documentation]    Verify connection management API access.

    ${result}=    Check FME Connection API

    Log To Console    ${\n}Connections API:
    Log To Console    HTTP: ${result}[status]

    Should Be Equal As Integers
    ...    ${result}[status]
    ...    200


TC07 - List Existing Connections
    [Documentation]    Retrieve accessible FME connections.

    ${connections}=    List FME Connections

    Log    ${connections}
    Log To Console    Connection listing succeeded

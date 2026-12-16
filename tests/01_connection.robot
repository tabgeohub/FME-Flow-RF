
*** Settings ***
Documentation    FME Flow Connection Tests
Library    ../libraries/FMEFlowLibrary.py

*** Test Cases ***
TC01 - Connect To FME Flow
    [Documentation]    Verify access to FME Flow REST API V4

    ${result}=    Check FME Flow Connection

    Should Be Equal As Integers    ${result}[status]    200

    Log    FME Flow connection successful
    Log    Repositories visible: ${result}[repository_count]

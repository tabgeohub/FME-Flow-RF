*** Settings ***
Library    ../libraries/FMEConnectionWorkspaceLibrary.py
Suite Setup       Connect To FME Flow
Suite Teardown    Disconnect From FME Flow

*** Test Cases ***
Inspect FME Flow Service
    ${result}=    Inspect FME Flow Service Fields
    Log To Console    ${result}
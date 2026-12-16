
*** Settings ***
Library    ../libraries/FMEConnectionWorkspaceLibrary.py

Suite Setup       Connect To FME Flow
Suite Teardown    Disconnect From FME Flow

*** Test Cases ***
TC13 - Inspect FME Service
    ${result}=    Inspect FME Service Configuration

    Log To Console    ${\n}${result}

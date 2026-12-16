
*** Settings ***
Library    ../libraries/FMEConnectionWorkspaceLibrary.py

Suite Setup       Connect To FME Flow
Suite Teardown    Disconnect From FME Flow

*** Test Cases ***
TC07 - Inspect Saved Connection
    ${result}=    Inspect Saved FME Connection
    Log To Console    ${result}

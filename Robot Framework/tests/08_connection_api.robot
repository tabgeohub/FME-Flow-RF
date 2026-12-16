
*** Settings ***
Library    ../libraries/FMEConnectionWorkspaceLibrary.py
Suite Setup       Connect To FME Flow
Suite Teardown    Disconnect From FME Flow

*** Test Cases ***
TC08 - Inspect Connection API
    ${result}=    Inspect Connection API Definitions
    Should Be True    ${result}

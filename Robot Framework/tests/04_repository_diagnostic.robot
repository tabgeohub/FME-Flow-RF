
*** Settings ***
Library    ../libraries/FMEConnectionWorkspaceLibrary.py

Suite Setup       Connect To FME Flow
Suite Teardown    Disconnect FME Workspace Session

*** Variables ***
${REPOSITORY}    RobotFramework_E2E_Test

*** Test Cases ***
TC04 - Verify Repository Before Upload
    ${result}=    Check Target Repository    ${REPOSITORY}

    Log To Console    ${\n}Repository: ${result}[repository]
    Log To Console    Status: ${result}[status]
    Log To Console    HTTP: ${result}[http_status]

    Should Be Equal As Integers    ${result}[http_status]    200

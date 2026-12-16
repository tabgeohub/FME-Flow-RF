
*** Settings ***
Documentation    Delete Robot Framework test repository
Library          ../libraries/FMEFlowLibrary.py

Suite Setup       Connect To FME Flow
Suite Teardown    Disconnect From FME Flow

*** Variables ***
${REPOSITORY_NAME}    RobotFramework_E2E_Test

*** Test Cases ***
TC06 - Delete Repository
    [Documentation]    Delete only the dedicated test repository.

    ${result}=    Delete FME Repository
    ...    ${REPOSITORY_NAME}
    ...    confirm=True

    Log To Console    ${\n}Repository: ${result}[repository]
    Log To Console    Status: ${result}[status]
    Log To Console    HTTP: ${result}[http_status]

    Should Be Equal    ${result}[status]    DELETED

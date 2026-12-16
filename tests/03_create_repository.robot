
*** Settings ***
Documentation    FME Flow Repository Creation Test
Library          ../libraries/FMEFlowLibrary.py

Suite Setup       Connect To FME Flow
Suite Teardown    Disconnect From FME Flow

*** Variables ***
${REPO_NAME}    RF_E2E_Test
${REPO_DESC}    Automated testing repository

*** Test Cases ***
TC02 - Create Repository
    [Documentation]    Verify repository creation permission.

    ${result}=    Create FME Repository Directly
    ...    ${REPO_NAME}
    ...    ${REPO_DESC}

    Log To Console    ${\n}Repository: ${result}[name]
    Log To Console    Status: ${result}[status]
    Log To Console    HTTP: ${result}[http_status]

    Should Be Equal    ${result}[status]    CREATED

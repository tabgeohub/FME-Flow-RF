
*** Settings ***
Documentation    FME Flow Workspace Upload Tests
Library    ../libraries/FMEFlowLibrary.py

Suite Setup       Connect To FME Flow
Suite Teardown    Disconnect From FME Flow

*** Variables ***
${REPOSITORY}       RF_E2E_Test
${WORKSPACE_PATH}   ${CURDIR}${/}..${/}workspaces${/}E2E_HealthCheck.fmw
${WORKSPACE_NAME}   E2E_HealthCheck.fmw

*** Test Cases ***
TC04 - Upload FME Workspace
    [Documentation]    Upload a test workspace to FME Flow.

    ${result}=    Upload FME Workspace
    ...    ${REPOSITORY}
    ...    ${WORKSPACE_PATH}

    Log To Console    Uploaded: ${result}[workspace]
    Log To Console    HTTP Status: ${result}[status]


TC05 - Verify Workspace Access
    [Documentation]    Verify the uploaded workspace exists.

    ${exists}=    Verify FME Workspace Exists
    ...    ${REPOSITORY}
    ...    ${WORKSPACE_NAME}

    Should Be True    ${exists}

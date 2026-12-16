*** Settings ***
Documentation    FME Flow workspace upload and verification tests
Library          ../libraries/FMEConnectionWorkspaceLibrary.py
Suite Setup       Connect To FME Flow
Suite Teardown    Disconnect From FME Flow

*** Variables ***
${REPOSITORY}       RobotFramework_E2E_Test
${WORKSPACE_DIR}    ${CURDIR}${/}..${/}workspaces

*** Test Cases ***
TC04 - Upload Main Workspace
    ${result}=    Upload FME Workspace
    ...    ${REPOSITORY}
    ...    ${WORKSPACE_DIR}${/}E2E_HealthCheck.fmw
    Log To Console    Main workspace upload HTTP: ${result}[status]

TC05 - Verify Main Workspace
    ${exists}=    Verify FME Workspace Exists
    ...    ${REPOSITORY}
    ...    E2E_HealthCheck.fmw
    Should Be True    ${exists}

TC06 - Upload Receiver Workspace
    ${result}=    Upload FME Workspace
    ...    ${REPOSITORY}
    ...    ${WORKSPACE_DIR}${/}E2E_SubscriptionReceiver.fmw
    Log To Console    Receiver workspace upload HTTP: ${result}[status]

TC07 - Verify Receiver Workspace
    ${exists}=    Verify FME Workspace Exists
    ...    ${REPOSITORY}
    ...    E2E_SubscriptionReceiver.fmw
    Should Be True    ${exists}

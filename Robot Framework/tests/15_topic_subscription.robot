*** Settings ***
Documentation     Step 3: FME Flow topic and workspace subscription checks
Library           ../libraries/FMETopicSubscriptionLibrary.py
Suite Setup       Connect To FME Flow Notifications
Suite Teardown    Disconnect From FME Flow Notifications

*** Variables ***
${TOPIC}             RF_E2E_TOPIC
${SUBSCRIPTION}      RF_E2E_SUBSCRIPTION
${REPOSITORY}        RobotFramework_E2E_Test
${RECEIVER}          E2E_SubscriptionReceiver.fmw
${SOURCE_PARAM}      NOTIFICATION_FILE

*** Test Cases ***
TC15 - Create Or Reuse Topic
    ${result}=    Ensure E2E Topic Exists    ${TOPIC}
    Log To Console    Topic: ${result}[result]
    ${verified}=    Verify E2E Topic    ${TOPIC}
    Should Be True    ${verified}[verified]

TC16 - Create Or Reuse Workspace Subscription
    ${result}=    Ensure E2E Workspace Subscription Exists
    ...    ${SUBSCRIPTION}    ${TOPIC}    ${REPOSITORY}    ${RECEIVER}    ${SOURCE_PARAM}
    Log To Console    Subscription: ${result}[result]

TC17 - Verify Subscription Configuration
    ${result}=    Verify E2E Subscription Configuration

    Should Be True    ${result}[verified]

    Log To Console    Subscription verified: ${result}[name]
    Log To Console    Enabled verified: ${result}[enabled_verified]


*** Settings ***
Documentation    FME Flow notification delivery test
Library          ../libraries/FMETopicSubscriptionLibrary.py

Suite Setup       Connect To FME Flow Notifications
Suite Teardown    Disconnect From FME Flow Notifications

*** Test Cases ***
TC19 - Publish Test ID To Topic
    [Documentation]    Publish a unique plain-text test ID.

    ${result}=    Publish E2E Test ID

    Should Be True    ${result}[published]

    Log To Console    Topic: ${result}[topic]
    Log To Console    Test ID: ${result}[test_id]
    Log To Console    HTTP: ${result}[http_status]


*** Settings ***
Documentation    Diagnose FME topic and subscription API access
Library          ../libraries/FMETopicSubscriptionLibrary.py

Suite Setup       Connect To FME Flow Notifications
Suite Teardown    Disconnect From FME Flow Notifications

*** Test Cases ***
TC15 - Diagnose Topic And Subscription Access
    ${results}=    Diagnose Topic Subscription Permissions

    FOR    ${name}    ${result}    IN    &{results}
        Log To Console    ${name}: ${result}
    END

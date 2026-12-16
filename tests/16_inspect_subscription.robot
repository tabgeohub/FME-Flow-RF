
*** Settings ***
Documentation    Inspect saved FME Workspace subscription
Library          ../libraries/FMETopicSubscriptionLibrary.py

Suite Setup       Connect To FME Flow Notifications
Suite Teardown    Disconnect From FME Flow Notifications

*** Test Cases ***
TC18 - Inspect Subscription Details
    ${result}=    Inspect E2E Subscription Details

    Log To Console    ${\n}Saved subscription configuration:

    FOR    ${key}    ${value}    IN    &{result}
        Log To Console    ${key}: ${value}
    END

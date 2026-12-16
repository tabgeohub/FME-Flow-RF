*** Settings ***
Documentation     Step 4 — one-time schedule → notifier → receiver; one fresh ID per suite.
Library           ../libraries/FMEScheduleExecutionLibrary.py
Suite Setup       Connect To FME Flow For Execution
Suite Teardown    Disconnect FME Execution Session

*** Test Cases ***
TC20 - Create Safe Schedule And Run ID
    ${test_id}=    Prepare Unique E2E Run    TST
    Log To Console    TEST_ID: ${test_id}
    ${schedule_id}=    Create Or Configure One Time E2E Schedule
    Log To Console    Schedule UUID: ${schedule_id}

TC21 - Trigger And Find Main Job
    ${trigger}=    Trigger E2E Schedule
    Log To Console    Trigger accepted: ${trigger}[triggered_at]
    ${main_id}=    Find And Verify Main Job
    Log To Console    Correlated main job: ${main_id}

TC22 - Validate Main Job
    ${main}=    Validate E2E Main Job
    Should Be Equal    ${main}[status]    success
    Log To Console    Main job SUCCESS: ${main}[job_id]
    Log To Console    Explicit notifier branch marker verified: ${main}[notifier_branch_verified]

TC23 - Validate Receiver And Exact Test ID
    ${receiver}=    Find And Validate E2E Receiver Job
    Should Be Equal    ${receiver}[status]    success
    Should Be True    ${receiver}[reader_content_verified]
    Log To Console    Receiver job SUCCESS: ${receiver}[job_id]
    Log To Console    Exact received text ID: ${receiver}[test_id]


*** Settings ***
Documentation    FME Flow Repository Tests
Library    ../libraries/FMEFlowLibrary.py

*** Variables ***
${REPOSITORY_NAME}       RobotFramework_E2E_Test
${REPOSITORY_DESC}       Repository for automated FME Flow testing

*** Test Cases ***
TC02 - Create FME Repository
    [Documentation]    Create a repository if it does not exist.

    ${result}=    Create FME Repository
    ...    ${REPOSITORY_NAME}
    ...    ${REPOSITORY_DESC}

    Log    Repository: ${result}[name]
    Log    Result: ${result}[status]

    Should Match Regexp    ${result}[status]    ^(CREATED|EXISTS)$


TC03 - Verify Repository Access
    [Documentation]    Verify that the repository is accessible.

    ${exists}=    Verify FME Repository Exists
    ...    ${REPOSITORY_NAME}

    Should Be True    ${exists}

    Log    Repository is accessible

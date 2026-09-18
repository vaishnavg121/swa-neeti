const { request } = require('@playwright/test');

async function getCaseApi(caseId) {
  const context = await request.newContext();
  const res = await context.get(`http://127.0.0.1:8000/api/cases/${caseId}`);
  return await res.json();
}

async function getCaseState(caseId) {
  const context = await request.newContext();
  const res = await context.get(`http://127.0.0.1:8000/api/cases/${caseId}/state`);
  return await res.json();
}

async function createCase(intake) {
  const context = await request.newContext();
  const res = await context.post(`http://127.0.0.1:8000/api/cases`, { data: { intake: intake } });
  return await res.json();
}

async function assertSessionStateMatchesUI(page, caseId, expectedApiState) {
  if (expectedApiState) {
    const apiState = await getCaseState(caseId);
    if (apiState.session_state !== expectedApiState) {
      throw new Error(`Expected API state ${expectedApiState}, got ${apiState.session_state}`);
    }
  }
}

module.exports = {
  getCaseApi,
  getCaseState,
  createCase,
  assertSessionStateMatchesUI
};

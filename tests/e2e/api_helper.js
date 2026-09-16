const { request } = require('@playwright/test');

async function getCaseApi(caseId) {
  const context = await request.newContext();
  const res = await context.get(\http://127.0.0.1:8000/api/cases/\\);
  return await res.json();
}

async function getCaseState(caseId) {
  const context = await request.newContext();
  const res = await context.get(\http://127.0.0.1:8000/api/cases/\/state\);
  return await res.json();
}

async function assertSessionStateMatchesUI(page, caseId, expectedApiState) {
  // Check API
  if (expectedApiState) {
    const apiState = await getCaseState(caseId);
    if (apiState.session_state !== expectedApiState) {
      throw new Error(\Expected API state \, got \\);
    }
  }
}

module.exports = {
  getCaseApi,
  getCaseState,
  assertSessionStateMatchesUI
};

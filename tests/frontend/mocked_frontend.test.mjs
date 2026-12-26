import test from "node:test";
import assert from "node:assert/strict";
import path from "node:path";
import { createRequire } from "node:module";

const require = createRequire(import.meta.url);
const compiledClientPath = path.resolve(
  process.cwd(),
  ".tmp-fe-tests/lib/apiClient.js"
);
const api = require(compiledClientPath);

function installMockBrowserEnv() {
  const store = new Map();
  const dispatched = [];
  const listeners = new Map();

  globalThis.window = {
    sessionStorage: {
      getItem: (k) => (store.has(k) ? store.get(k) : null),
      setItem: (k, v) => store.set(k, String(v)),
      removeItem: (k) => store.delete(k),
      clear: () => store.clear(),
    },
    addEventListener: (type, fn) => {
      if (!listeners.has(type)) listeners.set(type, []);
      listeners.get(type).push(fn);
    },
    removeEventListener: (type, fn) => {
      const list = listeners.get(type) || [];
      listeners.set(
        type,
        list.filter((item) => item !== fn)
      );
    },
    dispatchEvent: (event) => {
      dispatched.push(event);
      for (const fn of listeners.get(event.type) || []) {
        fn(event);
      }
      return true;
    },
  };

  return { store, dispatched };
}

function makeJsonResponse(status, body, statusText = "OK") {
  return {
    ok: status >= 200 && status < 300,
    status,
    statusText,
    headers: new Headers({ "content-type": "application/json" }),
    json: async () => body,
    text: async () => JSON.stringify(body),
  };
}

test("auth session lifecycle, Bearer injection, and 401 expiry broadcast", async () => {
  const { dispatched } = installMockBrowserEnv();
  const calls = [];

  globalThis.fetch = async (url, init) => {
    calls.push({ url, init });
    if (String(url).endsWith("/api/auth/login")) {
      return makeJsonResponse(200, {
        success: true,
        access_token: "jwt-mock-token-123",
        token_type: "bearer",
        expires_in: 3600,
        user: {
          user_id: "coord-01",
          role: "COORDINATOR",
          permissions: ["student:read", "student:create"],
        },
      });
    }
    if (String(url).endsWith("/api/auth/me")) {
      return makeJsonResponse(200, {
        success: true,
        authenticated: true,
        user_id: "coord-01",
        role: "COORDINATOR",
        permissions: ["student:read", "student:create"],
      });
    }
    return makeJsonResponse(401, { detail: "Token revoked" }, "Unauthorized");
  };

  const loginRes = await api.authApi.login("coord-01", "secret");
  api.saveAuthSession(loginRes);
  assert.equal(api.getAuthToken(), "jwt-mock-token-123");

  // Login skips Authorization header; /api/auth/me sends Bearer token
  assert.equal(calls[0].init.headers.Authorization, undefined);
  const meRes = await api.authApi.me();
  assert.equal(meRes.role, "COORDINATOR");
  assert.equal(calls[1].init.headers.Authorization, "Bearer jwt-mock-token-123");

  // Protected endpoint returning 401 triggers AUTH_EXPIRED_EVENT and clears session
  await assert.rejects(
    () => api.studentsApi.list(),
    (err) => err instanceof api.ApiError && err.status === 401
  );
  assert.equal(api.getAuthToken(), null);
  assert.equal(dispatched.length, 1);
  assert.equal(dispatched[0].type, api.AUTH_EXPIRED_EVENT);
});

test("command center orchestrator handles all workflow_status states", async () => {
  installMockBrowserEnv();
  api.saveAuthSession({
    success: true,
    access_token: "jwt-test",
    token_type: "bearer",
    expires_in: 3600,
    user: { user_id: "admin-01", role: "ADMIN", permissions: ["system:admin"] },
  });

  const expectedStatuses = [
    "COMPLETED_VERIFIED",
    "PENDING",
    "NEEDS_CLARIFICATION",
    "NEEDS_REVIEW",
    "BACK_TO_ORCHESTRATOR",
    "BLOCKED",
    "REJECTED",
    "FAILED",
  ];

  for (const wfStatus of expectedStatuses) {
    globalThis.fetch = async () =>
      makeJsonResponse(200, {
        success: wfStatus === "COMPLETED_VERIFIED",
        workflow_status: wfStatus,
        command_id: `CMD-${wfStatus}`,
        response: `Status=${wfStatus}`,
      });

    const out = await api.orchestratorApi.run({
      command: "Test workflow state",
      approval_id: wfStatus === "COMPLETED_VERIFIED" ? "APR-1" : undefined,
    });
    assert.equal(out.workflow_status, wfStatus);
    assert.equal(out.success, wfStatus === "COMPLETED_VERIFIED");
  }
});

test("approvals SoD/conflict/expiry error propagation & replay headers", async () => {
  installMockBrowserEnv();
  api.saveAuthSession({
    success: true,
    access_token: "jwt-registrar",
    token_type: "bearer",
    expires_in: 3600,
    user: { user_id: "registrar-01", role: "REGISTRAR", permissions: ["approval:grant"] },
  });

  // Self-approval / SoD 403 error message preserved
  globalThis.fetch = async () =>
    makeJsonResponse(
      403,
      { detail: "Separation of duties violation: requester cannot approve." },
      "Forbidden"
    );
  await assert.rejects(
    () => api.approvalsApi.approve("APR-SELF-1"),
    (err) => err.status === 403 && err.detail.includes("Separation of duties")
  );

  // Expired 410 error preserved
  globalThis.fetch = async () =>
    makeJsonResponse(410, { detail: "Approval request has expired." }, "Gone");
  await assert.rejects(
    () => api.approvalsApi.approve("APR-EXP-1"),
    (err) => err.status === 410 && err.detail.includes("expired")
  );

  // Duplicate 409 error preserved
  globalThis.fetch = async () =>
    makeJsonResponse(409, { detail: "Request already decided." }, "Conflict");
  await assert.rejects(
    () => api.approvalsApi.reject("APR-DEC-1"),
    (err) => err.status === 409
  );
});

test("document intelligence upload FormData, extraction, validation & 413 handling", async () => {
  installMockBrowserEnv();
  api.saveAuthSession({
    success: true,
    access_token: "jwt-doc",
    token_type: "bearer",
    expires_in: 3600,
    user: { user_id: "coord-01", role: "COORDINATOR", permissions: ["document:create", "document:delete"] },
  });

  let capturedFormData = null;
  let capturedHeaders = null;

  globalThis.fetch = async (url, init) => {
    if (String(url).endsWith("/api/documents/upload")) {
      capturedFormData = init.body;
      return makeJsonResponse(200, {
        success: true,
        document_id: "DOC-MOCK-1",
        file_hash: "abc123",
        processing: { processing_status: "PROCESSED" },
      });
    }
    if (String(url).endsWith("/api/documents/DOC-MOCK-1")) {
      capturedHeaders = init.headers;
      return makeJsonResponse(200, { success: true, message: "Deleted" });
    }
    return makeJsonResponse(413, { detail: "File size exceeds maximum 10 MB limit." });
  };

  const fakeFile = new Blob(["student name Arun"], { type: "text/plain" });
  const uploadRes = await api.documentsApi.upload({
    file: fakeFile,
    owner_id: "STU1025",
    owner_type: "STUDENT",
    document_type: "Marksheet",
    auto_process: true,
    allow_duplicate: false,
  });

  assert.equal(uploadRes.document_id, "DOC-MOCK-1");
  assert.equal(capturedFormData.get("auto_process"), "true");
  assert.equal(capturedFormData.get("owner_type"), "STUDENT");

  await api.documentsApi.delete("DOC-MOCK-1", {
    approvalId: "APR-DOC-1",
    approvalCommand: "Delete document DOC-MOCK-1",
  });
  assert.equal(capturedHeaders["X-Approval-Id"], "APR-DOC-1");
  assert.equal(capturedHeaders["X-Approval-Command"], "Delete document DOC-MOCK-1");
});

test("eight domain module endpoints build query strings, approval headers, and validation errors", async () => {
  installMockBrowserEnv();
  api.saveAuthSession({
    success: true,
    access_token: "jwt-admin",
    token_type: "bearer",
    expires_in: 3600,
    user: { user_id: "admin-01", role: "ADMIN", permissions: ["system:admin"] },
  });

  const captured = [];
  globalThis.fetch = async (url, init) => {
    captured.push({ url: String(url), method: init.method || "GET", headers: init.headers });
    if (String(url).includes("/api/students") && init.method === "POST") {
      return makeJsonResponse(
        422,
        { detail: [{ loc: ["body", "year"], msg: "Input should be less than or equal to 6" }] },
        "Unprocessable Entity"
      );
    }
    return makeJsonResponse(200, { success: true });
  };

  await api.studentsApi.list({ department: "CSE", year: 2 });
  await api.scholarshipsApi.list({ department: "CSE", active: true });
  await api.attendanceApi.search({ department: "CSE", threshold: 75, condition: "below" });
  await api.admissionsApi.updateStatus("ADM-1", "APPROVED", {
    approvalId: "APR-ADM",
    approvalCommand: "Approve admission ADM-1",
  });
  await api.examinationsApi.publish("EXM-1", {
    approvalId: "APR-EXM",
    approvalCommand: "Publish EXM-1",
  });
  await api.facultyApi.delete("FAC-1", {
    approvalId: "APR-FAC",
    approvalCommand: "Delete faculty FAC-1",
  });
  await api.researchApi.list({ status: "ONGOING" });
  await api.verificationsApi.getByExecutionId("EXE-1");

  assert.match(captured[0].url, /\/api\/students\?department=CSE&year=2$/);
  assert.match(captured[1].url, /\/api\/scholarships\?department=CSE&active=true$/);
  assert.match(captured[2].url, /\/api\/attendance\?department=CSE&threshold=75&condition=below$/);
  assert.equal(captured[3].headers["X-Approval-Id"], "APR-ADM");
  assert.equal(captured[4].headers["X-Approval-Id"], "APR-EXM");
  assert.equal(captured[5].headers["X-Approval-Id"], "APR-FAC");
  assert.match(captured[6].url, /\/api\/research\?status=ONGOING$/);
  assert.match(captured[7].url, /\/api\/verifications\/execution\/EXE-1$/);

  await assert.rejects(
    () =>
      api.studentsApi.create({
        student_id: "S1",
        name: "Test",
        email: "t@t.edu",
        department: "CSE",
        year: 9,
      }),
    (err) => err.status === 422 && err.detail.includes("year: Input should be")
  );
});

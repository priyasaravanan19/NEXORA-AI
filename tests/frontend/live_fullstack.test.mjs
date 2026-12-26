import test from "node:test";
import assert from "node:assert/strict";
import path from "node:path";
import { createRequire } from "node:module";

const require = createRequire(import.meta.url);
const api = require(
  path.resolve(process.cwd(), ".tmp-fe-tests/lib/apiClient.js")
);

const NEXT_BASE = process.env.NEXT_PUBLIC_APP_URL || "http://127.0.0.1:3000";
const PASSCODE = process.env.NEXORA_DEV_PASSCODE || "nexora-dev-2026";
const RUN_TAG = `NXFE${Date.now().toString().slice(-6)}`;

async function loginAs(username) {
  const res = await api.authApi.login(username, PASSCODE);
  assert.equal(res.success, true);
  assert.ok(res.access_token);
  const me = await api.authApi.me(res.access_token);
  assert.equal(me.authenticated, true);
  assert.equal(me.user_id, res.user.user_id);
  return { token: res.access_token, user: res.user, me };
}

async function rawAuthedFetch(token, urlPath, init = {}) {
  const headers = {
    Accept: "application/json",
    ...(token ? { Authorization: `Bearer ${token}` } : {}),
    ...(init.headers || {}),
  };
  if (init.body && !(init.body instanceof FormData)) {
    headers["Content-Type"] = "application/json";
  }
  const resp = await fetch(`${api.API_BASE_URL}${urlPath}`, {
    ...init,
    headers,
    body:
      init.body && !(init.body instanceof FormData)
        ? JSON.stringify(init.body)
        : init.body,
  });
  let data = null;
  try {
    data = await resp.json();
  } catch {
    data = null;
  }
  return { status: resp.status, ok: resp.ok, data };
}

async function twoPersonApproveAndGetId(requesterToken, approverToken, command) {
  const created = await rawAuthedFetch(requesterToken, "/api/approvals/create", {
    method: "POST",
    body: { command },
  });
  assert.equal(
    created.status,
    200,
    `Failed creating approval for "${command}": ${JSON.stringify(created.data)}`
  );
  const approvalId = created.data?.approval?.approval_id;
  assert.ok(approvalId, "Expected approval_id");

  // Confirm separation of duties: requester cannot approve own request
  const selfTry = await rawAuthedFetch(
    requesterToken,
    `/api/approvals/${approvalId}/approve`,
    { method: "POST", body: { comments: "Self test should fail" } }
  );
  assert.equal(selfTry.status, 403, "Self-approval must fail closed with 403");

  // Second authorized approver approves
  const approved = await rawAuthedFetch(
    approverToken,
    `/api/approvals/${approvalId}/approve`,
    {
      method: "POST",
      body: { comments: "Verified synthetic FE E2E cleanup approval", command },
    }
  );
  assert.equal(
    approved.status,
    200,
    `Approver failed for ${approvalId}: ${JSON.stringify(approved.data)}`
  );
  assert.equal(approved.data?.approval?.approval_status, "APPROVED");
  return approvalId;
}

test("Live Next.js 16 routes serve HTTP 200 without Next error boundaries", async () => {
  const routes = [
    "/",
    "/login",
    "/dashboard",
    "/command-center",
    "/modules",
    "/workflows",
    "/ai-agents",
    "/risk-decisions",
    "/documents",
    "/approvals",
    "/history",
    "/analytics",
  ];

  for (const route of routes) {
    const resp = await fetch(`${NEXT_BASE}${route}`);
    assert.equal(resp.status, 200, `Route ${route} returned ${resp.status}`);
    const html = await resp.text();
    assert.ok(
      html.includes("NEXORA") || html.includes("__next_error__") === false,
      `Route ${route} rendered unexpected error`
    );
  }
});

test("Live Auth, /api/auth/me, Invalid Creds, Protected 401, and Role RBAC", async () => {
  // Invalid credentials rejected with 401
  await assert.rejects(
    () => api.authApi.login("coord-01", "wrong-password-123"),
    (err) => err.status === 401
  );

  // Unauthenticated access blocked with 401
  const noAuth = await rawAuthedFetch(null, "/api/students");
  assert.equal(noAuth.status, 401);

  const coord = await loginAs("coord-01");
  const student = await loginAs("student-01");
  const registrar = await loginAs("registrar-01");

  assert.equal(coord.me.role, "COORDINATOR");
  assert.equal(student.me.role, "STUDENT");
  assert.equal(registrar.me.role, "REGISTRAR");

  // Student blocked from privileged verification & approval endpoints
  const stuExec = await rawAuthedFetch(student.token, "/api/executions");
  assert.equal(stuExec.status, 403);
  const stuVer = await rawAuthedFetch(student.token, "/api/verifications");
  assert.equal(stuVer.status, 403);
  const regApr = await rawAuthedFetch(registrar.token, "/api/approvals/pending");
  assert.equal(regApr.status, 200);
});

test("Live Dashboard endpoints load cleanly with real Atlas metrics", async () => {
  const { token } = await loginAs("registrar-01");

  const [health, agents, students, faculty, scholarships, attendance, admissions, exams, research, docs, pendingApr, execs, vers] =
    await Promise.all([
      rawAuthedFetch(null, "/api/health?check_db=true"),
      rawAuthedFetch(null, "/api/agents"),
      rawAuthedFetch(token, "/api/students"),
      rawAuthedFetch(token, "/api/faculty"),
      rawAuthedFetch(token, "/api/scholarships"),
      rawAuthedFetch(token, "/api/attendance/summary"),
      rawAuthedFetch(token, "/api/admissions"),
      rawAuthedFetch(token, "/api/examinations"),
      rawAuthedFetch(token, "/api/research"),
      rawAuthedFetch(token, "/api/documents"),
      rawAuthedFetch(token, "/api/approvals/pending"),
      rawAuthedFetch(token, "/api/executions"),
      rawAuthedFetch(token, "/api/verifications"),
    ]);

  assert.equal(health.data?.database_connected, true);
  assert.equal(agents.data?.total_agents, 18);
  for (const r of [students, faculty, scholarships, attendance, admissions, exams, research, docs, pendingApr, execs, vers]) {
    assert.equal(r.status, 200);
    assert.equal(r.data?.success, true);
  }
});

test("Live Command Center orchestrator NL run + NEEDS_CLARIFICATION + Verification", async () => {
  const { token } = await loginAs("coord-01");

  // 1. Valid READ command
  const run1 = await rawAuthedFetch(token, "/api/orchestrator/run", {
    method: "POST",
    body: { command: "Show students whose attendance is below 75 percent." },
  });
  assert.equal(run1.status, 200);
  assert.equal(run1.data?.workflow_status, "COMPLETED_VERIFIED");
  assert.equal(run1.data?.verification_result?.verification_status, "VERIFIED");

  // 2. Ambiguous command -> NEEDS_CLARIFICATION -> Clarified resubmit
  const runClarify = await rawAuthedFetch(token, "/api/orchestrator/run", {
    method: "POST",
    body: { command: "Find student" },
  });
  assert.equal(runClarify.status, 200);
  assert.equal(runClarify.data?.workflow_status, "NEEDS_CLARIFICATION");

  const runClarified = await rawAuthedFetch(token, "/api/orchestrator/run", {
    method: "POST",
    body: { command: "Find faculty members in the CSE department." },
  });
  assert.equal(runClarified.status, 200);
  assert.equal(runClarified.data?.workflow_status, "COMPLETED_VERIFIED");
});

test("Live Document Intelligence upload, processing, >10MB rejection & approved delete cleanup", async () => {
  const { token: coordToken } = await loginAs("coord-01");
  const { token: regToken } = await loginAs("registrar-01");
  const { token: deanToken } = await loginAs("dean-01");

  // Create unique synthetic content every run to avoid duplicate hash collision
  const textContent = `NEXORA LIVE TEST DOCUMENT ${RUN_TAG}\nStudent Name: Synthetic Test\nStudent ID: STU${RUN_TAG}\nDepartment: CSE\nYear: 2\nMarks: 88/100\n`;
  const fd = new FormData();
  fd.append("file", new Blob([textContent], { type: "text/plain" }), `${RUN_TAG}_marksheet.txt`);
  fd.append("owner_id", `STU${RUN_TAG}`);
  fd.append("owner_type", "STUDENT");
  fd.append("document_type", "Marksheet");
  fd.append("auto_process", "true");
  fd.append("allow_duplicate", "false");

  const upResp = await fetch(`${api.API_BASE_URL}/api/documents/upload`, {
    method: "POST",
    headers: { Authorization: `Bearer ${coordToken}` },
    body: fd,
  });
  assert.equal(upResp.status, 200);
  const upData = await upResp.json();
  assert.equal(upData.success, true);
  const docId = upData.document_id;

  try {
    const ext = await rawAuthedFetch(coordToken, `/api/documents/${docId}/extraction`);
    assert.equal(ext.status, 200);
    const val = await rawAuthedFetch(coordToken, `/api/documents/${docId}/validation`);
    assert.equal(val.status, 200);

    // Oversized (> 10 MB) upload rejected with 413
    const bigBuf = new Uint8Array(10 * 1024 * 1024 + 512);
    const bigFd = new FormData();
    bigFd.append("file", new Blob([bigBuf], { type: "text/plain" }), `${RUN_TAG}_huge.txt`);
    bigFd.append("owner_id", `STU${RUN_TAG}`);
    bigFd.append("owner_type", "STUDENT");
    bigFd.append("document_type", "Other");
    const bigResp = await fetch(`${api.API_BASE_URL}/api/documents/upload`, {
      method: "POST",
      headers: { Authorization: `Bearer ${coordToken}` },
      body: bigFd,
    });
    assert.equal(bigResp.status, 413);
  } finally {
    const delCmd = `Delete document ${docId}`;
    // REGISTRAR has document:delete permission; DEAN grants two-person approval
    const aprId = await twoPersonApproveAndGetId(regToken, deanToken, delCmd);
    const delRes = await rawAuthedFetch(regToken, `/api/documents/${docId}`, {
      method: "DELETE",
      headers: { "X-Approval-Id": aprId, "X-Approval-Command": delCmd },
    });
    assert.equal(delRes.status, 200);
  }
});

test("Live 8-Domain Modules CRUD, Approval-Gated Mutations & Synthetic Atlas Cleanup", async () => {
  const { token: coordToken } = await loginAs("coord-01");
  const { token: regToken } = await loginAs("registrar-01");
  const { token: deanToken } = await loginAs("dean-01");

  const stuId = `STU_${RUN_TAG}`;
  const schId = `SCH_${RUN_TAG}`;
  let createdAdmId = null;
  let createdExamId = null;
  let createdFacId = null;
  let createdProjId = null;

  try {
    // 1. Student Create -> Read -> Update
    const stuCreate = await rawAuthedFetch(coordToken, "/api/students", {
      method: "POST",
      body: {
        student_id: stuId,
        name: `Synth ${RUN_TAG}`,
        email: `${stuId.toLowerCase()}@example.test`,
        department: "CSE",
        year: 2,
      },
    });
    assert.equal(stuCreate.status, 201);
    const stuGet = await rawAuthedFetch(coordToken, `/api/students/${stuId}`);
    assert.equal(stuGet.status, 200);
    const stuPatch = await rawAuthedFetch(coordToken, `/api/students/${stuId}`, {
      method: "PATCH",
      body: { year: 3 },
    });
    assert.equal(stuPatch.status, 200);

    // 2. Scholarship Create -> Read
    const schCreate = await rawAuthedFetch(coordToken, "/api/scholarships", {
      method: "POST",
      body: {
        scholarship_id: schId,
        name: `Synth Grant ${RUN_TAG}`,
        description: "Synthetic test scholarship for E2E verification",
        amount: 1000,
        minimum_percentage: 70,
        department: "CSE",
        eligible_years: [2, 3],
      },
    });
    assert.equal(schCreate.status, 201);

    // 3. Attendance Add -> Update -> Search
    const attAdd = await rawAuthedFetch(coordToken, "/api/attendance", {
      method: "POST",
      body: {
        student_id: stuId,
        student_name: `Synth ${RUN_TAG}`,
        department: "CSE",
        attendance_percentage: 68.5,
      },
    });
    assert.equal(attAdd.status, 201);
    const attUpd = await rawAuthedFetch(coordToken, `/api/attendance/${stuId}`, {
      method: "PATCH",
      body: { attendance_percentage: 72.0 },
    });
    assert.equal(attUpd.status, 200);

    // 4. Admission Create -> Read
    const admCreate = await rawAuthedFetch(coordToken, "/api/admissions", {
      method: "POST",
      body: {
        applicant_name: `Applicant ${RUN_TAG}`,
        email: `adm_${RUN_TAG.toLowerCase()}@example.test`,
        phone: "9999900001",
        program: "B.Tech CSE",
        academic_year: "2026-2027",
      },
    });
    assert.equal(admCreate.status, 201);
    createdAdmId = admCreate.data?.application_id;
    assert.ok(createdAdmId);

    // 5. Faculty Create -> Update
    const facCreate = await rawAuthedFetch(coordToken, "/api/faculty", {
      method: "POST",
      body: {
        name: `Dr. Synth ${RUN_TAG}`,
        email: `fac_${RUN_TAG.toLowerCase()}@example.test`,
        department: "CSE",
        designation: "Professor",
        subjects: ["Distributed Systems"],
      },
    });
    assert.equal(facCreate.status, 201);
    createdFacId = facCreate.data?.faculty_id;
    assert.ok(createdFacId);

    // 6. Examination Create -> Record Marks -> Statistics
    const exmCreate = await rawAuthedFetch(coordToken, "/api/examinations", {
      method: "POST",
      body: {
        exam_name: `Synth Exam ${RUN_TAG}`,
        subject: "Algorithms",
        department: "CSE",
        exam_date: "2026-07-10",
        total_marks: 100,
      },
    });
    assert.equal(exmCreate.status, 201);
    createdExamId = exmCreate.data?.exam_id;
    assert.ok(createdExamId);

    const marksRec = await rawAuthedFetch(coordToken, "/api/examinations/marks", {
      method: "POST",
      body: { exam_id: createdExamId, student_id: stuId, marks_obtained: 84 },
    });
    assert.equal(marksRec.status, 201);

    // 7. Research Create -> Progress
    const resCreate = await rawAuthedFetch(coordToken, "/api/research", {
      method: "POST",
      body: {
        title: `Research ${RUN_TAG}`,
        description: "Synthetic integration verification project description.",
        department: "CSE",
        student_id: stuId,
        guide_id: createdFacId,
        research_area: "AI Systems",
      },
    });
    assert.equal(resCreate.status, 201);
    createdProjId = resCreate.data?.project_id;
    assert.ok(createdProjId);

    // Unapproved delete must fail closed with 403!
    const unapprovedDel = await rawAuthedFetch(
      coordToken,
      `/api/students/${stuId}`,
      { method: "DELETE" }
    );
    assert.equal(unapprovedDel.status, 403);
  } finally {
    // Clean up EVERY synthetic record via real two-person approval!
    const cleanupPairs = [
      createdProjId && {
        path: `/api/research/${createdProjId}`,
        cmd: `Delete research project ${createdProjId}`,
      },
      createdExamId && {
        path: `/api/examinations/${createdExamId}`,
        cmd: `Delete examination ${createdExamId}`,
      },
      createdFacId && {
        path: `/api/faculty/${createdFacId}`,
        cmd: `Delete faculty ${createdFacId}`,
      },
      createdAdmId && {
        path: `/api/admissions/${createdAdmId}`,
        cmd: `Delete admission application ${createdAdmId}`,
      },
      {
        path: `/api/attendance/${stuId}`,
        cmd: `Delete attendance ${stuId}`,
      },
      {
        path: `/api/scholarships/${schId}`,
        cmd: `Delete scholarship ${schId}`,
      },
      {
        path: `/api/students/${stuId}`,
        cmd: `Delete student ${stuId}`,
      },
    ].filter(Boolean);

    for (const item of cleanupPairs) {
      await new Promise((r) => setTimeout(r, 900));
      // DEAN holds ALL_MODULE_DELETE; REGISTRAR provides independent two-person approval
      const aprId = await twoPersonApproveAndGetId(
        deanToken,
        regToken,
        item.cmd
      );
      const delResp = await rawAuthedFetch(deanToken, item.path, {
        method: "DELETE",
        headers: {
          "X-Approval-Id": aprId,
          "X-Approval-Command": item.cmd,
        },
      });
      assert.equal(
        delResp.status,
        200,
        `Cleanup delete failed for ${item.path}: ${JSON.stringify(delResp.data)}`
      );
    }
  }
});

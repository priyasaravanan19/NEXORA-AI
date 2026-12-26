"use client";

import React, { useCallback, useEffect, useState } from "react";
import { Plus, Search, Trash2, Edit3, CheckCircle2 } from "lucide-react";
import {
  admissionsApi,
  attendanceApi,
  getApiErrorMessage,
  scholarshipsApi,
  studentsApi,
} from "@/lib/apiClient";
import {
  AdmissionRecord,
  AttendanceRecordItem,
  AttendanceSummaryResponse,
  ScholarshipApplicationRecord,
  ScholarshipRecord,
  StudentRecord,
} from "@/lib/types";
import { useAuth } from "@/components/auth/AuthContext";
import {
  MODULE_PAGE_SIZE,
  ModuleNotice,
  PaginationControls,
  PendingApprovalTarget,
} from "./shared";

interface PanelCommonProps {
  onNotice: (notice: ModuleNotice) => void;
  onRequestApprovalAction: (target: PendingApprovalTarget) => void;
}

// ---------------------------------------------------------------------------
// 1. STUDENT MANAGEMENT TAB
// ---------------------------------------------------------------------------

export function StudentModulePanel({
  onNotice,
  onRequestApprovalAction,
}: PanelCommonProps) {
  const { hasPermission } = useAuth();
  const [students, setStudents] = useState<StudentRecord[]>([]);
  const [loading, setLoading] = useState(true);
  const [page, setPage] = useState(1);

  const [nameFilter, setNameFilter] = useState("");
  const [deptFilter, setDeptFilter] = useState("");
  const [yearFilter, setYearFilter] = useState("");

  const [form, setForm] = useState({
    student_id: "",
    name: "",
    email: "",
    department: "CSE",
    year: "2",
    percentage: "",
  });
  const [editingId, setEditingId] = useState<string | null>(null);

  const loadStudents = useCallback(async () => {
    try {
      const res = await studentsApi.list({
        name: nameFilter || undefined,
        department: deptFilter || undefined,
        year: yearFilter ? Number(yearFilter) : undefined,
      });
      setStudents(res.students ?? []);
      setPage(1);
    } catch (err) {
      onNotice({ kind: "error", text: getApiErrorMessage(err) });
    } finally {
      setLoading(false);
    }
  }, [deptFilter, nameFilter, onNotice, yearFilter]);

  useEffect(() => {
    const t = window.setTimeout(() => {
      void loadStudents();
    }, 0);
    return () => window.clearTimeout(t);
  }, [loadStudents]);

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      if (editingId) {
        const pctVal = form.percentage.trim()
          ? Number(form.percentage)
          : undefined;
        const res = await studentsApi.update(editingId, {
          name: form.name,
          email: form.email,
          department: form.department,
          year: Number(form.year),
          ...(pctVal !== undefined && !Number.isNaN(pctVal)
            ? { percentage: pctVal }
            : {}),
        });
        onNotice({
          kind: "success",
          text: res.message || `Updated student ${editingId}.`,
        });
        setEditingId(null);
      } else {
        const pctVal = form.percentage.trim()
          ? Number(form.percentage)
          : undefined;
        const res = await studentsApi.create({
          student_id: form.student_id.trim(),
          name: form.name.trim(),
          email: form.email.trim(),
          department: form.department.trim(),
          year: Number(form.year),
          ...(pctVal !== undefined && !Number.isNaN(pctVal)
            ? { percentage: pctVal }
            : {}),
        });
        onNotice({
          kind: "success",
          text: res.message || `Registered student ${form.student_id}.`,
        });
      }
      setForm({
        student_id: "",
        name: "",
        email: "",
        department: "CSE",
        year: "2",
        percentage: "",
      });
      await loadStudents();
    } catch (err) {
      onNotice({ kind: "error", text: getApiErrorMessage(err) });
    }
  };

  const paged = students.slice(
    (page - 1) * MODULE_PAGE_SIZE,
    page * MODULE_PAGE_SIZE
  );

  return (
    <div className="space-y-5">
      {hasPermission("student:create") && (
        <form
          onSubmit={handleSave}
          className="rounded-2xl border border-[#1E3A5F] bg-[#102440] p-4 space-y-3"
        >
          <div className="flex items-center justify-between">
            <h3 className="text-sm font-semibold text-[#F8FAFC]">
              {editingId
                ? `Update Student (${editingId})`
                : "Register New Student"}
            </h3>
            {editingId && (
              <button
                type="button"
                onClick={() => {
                  setEditingId(null);
                  setForm({
                    student_id: "",
                    name: "",
                    email: "",
                    department: "CSE",
                    year: "2",
                    percentage: "",
                  });
                }}
                className="text-xs text-[#60A5FA] cursor-pointer"
              >
                Cancel Edit
              </button>
            )}
          </div>
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-2.5 text-xs">
            <input
              type="text"
              required
              disabled={Boolean(editingId)}
              value={form.student_id}
              onChange={(e) => setForm({ ...form, student_id: e.target.value })}
              placeholder="Student ID (e.g. STU2099)"
              className="rounded-xl border border-[#1E3A5F] bg-[#071426] px-3 py-2 text-[#F8FAFC] disabled:opacity-60"
            />
            <input
              type="text"
              required
              value={form.name}
              onChange={(e) => setForm({ ...form, name: e.target.value })}
              placeholder="Full Name"
              className="rounded-xl border border-[#1E3A5F] bg-[#071426] px-3 py-2 text-[#F8FAFC]"
            />
            <input
              type="email"
              required
              value={form.email}
              onChange={(e) => setForm({ ...form, email: e.target.value })}
              placeholder="Email"
              className="rounded-xl border border-[#1E3A5F] bg-[#071426] px-3 py-2 text-[#F8FAFC]"
            />
            <input
              type="text"
              required
              value={form.department}
              onChange={(e) => setForm({ ...form, department: e.target.value })}
              placeholder="Department"
              className="rounded-xl border border-[#1E3A5F] bg-[#071426] px-3 py-2 text-[#F8FAFC]"
            />
            <div className="flex gap-2">
              <input
                type="number"
                min={1}
                max={6}
                required
                value={form.year}
                onChange={(e) => setForm({ ...form, year: e.target.value })}
                placeholder="Year"
                className="w-16 rounded-xl border border-[#1E3A5F] bg-[#071426] px-2.5 py-2 text-[#F8FAFC]"
              />
              <input
                type="number"
                min={0}
                max={100}
                step="0.1"
                value={form.percentage}
                onChange={(e) =>
                  setForm({ ...form, percentage: e.target.value })
                }
                placeholder="%"
                title="Academic percentage (used for scholarship eligibility)"
                className="w-16 rounded-xl border border-[#1E3A5F] bg-[#071426] px-2.5 py-2 text-[#F8FAFC]"
              />
              <button
                type="submit"
                className="flex-1 inline-flex items-center justify-center gap-1 rounded-xl bg-gradient-to-r from-[#3B82F6] to-[#2563EB] px-3 py-2 font-semibold text-[#F8FAFC] cursor-pointer"
              >
                <Plus className="w-3.5 h-3.5" />
                <span>{editingId ? "Save" : "Create"}</span>
              </button>
            </div>
          </div>
        </form>
      )}

      {/* Search & Filters */}
      <div className="rounded-2xl border border-[#1E3A5F] bg-[#102440] p-4 flex flex-wrap items-center gap-2.5 text-xs">
        <Search className="w-4 h-4 text-[#60A5FA]" />
        <input
          type="text"
          value={nameFilter}
          onChange={(e) => setNameFilter(e.target.value)}
          placeholder="Filter by name..."
          className="rounded-xl border border-[#1E3A5F] bg-[#071426] px-3 py-1.5 text-[#F8FAFC]"
        />
        <input
          type="text"
          value={deptFilter}
          onChange={(e) => setDeptFilter(e.target.value)}
          placeholder="Department (e.g. CSE)"
          className="rounded-xl border border-[#1E3A5F] bg-[#071426] px-3 py-1.5 text-[#F8FAFC]"
        />
        <input
          type="number"
          min={1}
          max={6}
          value={yearFilter}
          onChange={(e) => setYearFilter(e.target.value)}
          placeholder="Year"
          className="w-24 rounded-xl border border-[#1E3A5F] bg-[#071426] px-3 py-1.5 text-[#F8FAFC]"
        />
        <button
          type="button"
          onClick={() => void loadStudents()}
          className="rounded-xl border border-[#3B82F6]/50 bg-[#142B49] px-3 py-1.5 font-medium text-[#F8FAFC] cursor-pointer"
        >
          Search
        </button>
      </div>

      {/* Table */}
      <div className="rounded-2xl border border-[#1E3A5F] bg-[#102440] overflow-hidden">
        {loading ? (
          <div className="p-5 text-xs text-[#A9BBD1]">Loading students...</div>
        ) : students.length === 0 ? (
          <div className="p-5 text-xs text-[#A9BBD1]">
            No student records matched.
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs border-collapse">
              <thead>
                <tr className="border-b border-[#1E3A5F] bg-[#0B1B32] font-mono text-[10px] uppercase text-[#A9BBD1]">
                  <th className="py-3 px-4">ID</th>
                  <th className="py-3 px-4">Name</th>
                  <th className="py-3 px-4">Email</th>
                  <th className="py-3 px-4">Dept / Year</th>
                  <th className="py-3 px-4 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#1E3A5F]/65">
                {paged.map((stu) => (
                  <tr key={stu.student_id} className="hover:bg-[#142B49]/45">
                    <td className="py-3 px-4 font-mono text-[#60A5FA]">
                      {stu.student_id}
                    </td>
                    <td className="py-3 px-4 font-medium text-[#F8FAFC]">
                      {stu.name}
                    </td>
                    <td className="py-3 px-4 text-[#A9BBD1]">{stu.email}</td>
                    <td className="py-3 px-4">
                      {stu.department} · Year {stu.year}
                      {stu.percentage !== undefined && stu.percentage !== null
                        ? ` · ${stu.percentage}%`
                        : ""}
                    </td>
                    <td className="py-3 px-4 text-right space-x-2 whitespace-nowrap">
                      {hasPermission("student:update") && (
                        <button
                          type="button"
                          onClick={() => {
                            setEditingId(stu.student_id);
                            setForm({
                              student_id: stu.student_id,
                              name: stu.name,
                              email: stu.email,
                              department: stu.department,
                              year: String(stu.year),
                              percentage:
                                stu.percentage !== undefined &&
                                stu.percentage !== null
                                  ? String(stu.percentage)
                                  : "",
                            });
                          }}
                          className="inline-flex items-center gap-1 rounded-lg border border-[#1E3A5F] bg-[#0B1B32] px-2.5 py-1 text-[11px] text-[#F8FAFC] cursor-pointer"
                        >
                          <Edit3 className="w-3 h-3 text-[#60A5FA]" />
                          <span>Edit</span>
                        </button>
                      )}
                      {hasPermission("student:delete") && (
                        <button
                          type="button"
                          onClick={() =>
                            onRequestApprovalAction({
                              title: `Delete Student ${stu.student_id}`,
                              description:
                                "Student deletion requires verified backend approval.",
                              defaultCommand: `Delete student ${stu.student_id}`,
                              confirmLabel: "Execute Approved Delete",
                              onExecute: async (aid, cmd) => {
                                const res = await studentsApi.delete(
                                  stu.student_id,
                                  { approvalId: aid, approvalCommand: cmd }
                                );
                                onNotice({
                                  kind: "success",
                                  text:
                                    res.message ||
                                    `Deleted student ${stu.student_id}.`,
                                });
                                await loadStudents();
                              },
                            })
                          }
                          className="inline-flex items-center gap-1 rounded-lg border border-red-400/45 bg-red-950/35 px-2.5 py-1 text-[11px] text-red-200 cursor-pointer"
                        >
                          <Trash2 className="w-3 h-3" />
                          <span>Delete</span>
                        </button>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
        <PaginationControls
          page={page}
          totalItems={students.length}
          onPageChange={setPage}
        />
      </div>
    </div>
  );
}

// ---------------------------------------------------------------------------
// 2. SCHOLARSHIP MANAGEMENT TAB
// ---------------------------------------------------------------------------

export function ScholarshipModulePanel({
  onNotice,
  onRequestApprovalAction,
}: PanelCommonProps) {
  const { hasPermission } = useAuth();
  const [scholarships, setScholarships] = useState<ScholarshipRecord[]>([]);
  const [applications, setApplications] = useState<
    ScholarshipApplicationRecord[]
  >([]);
  const [loading, setLoading] = useState(true);
  const [page, setPage] = useState(1);

  const [newSch, setNewSch] = useState({
    scholarship_id: "",
    name: "",
    description: "",
    amount: "25000",
    minimum_percentage: "75",
    department: "CSE",
    eligible_years: "2,3,4",
  });

  const [eligStudentId, setEligStudentId] = useState("");
  const [eligSchId, setEligSchId] = useState("");
  const [eligResult, setEligResult] = useState<string | null>(null);

  const [applyStudentId, setApplyStudentId] = useState("");
  const [applySchId, setApplySchId] = useState("");

  const loadData = useCallback(async () => {
    const [schRes, appsRes] = await Promise.allSettled([
      scholarshipsApi.list(),
      scholarshipsApi.listApplications(),
    ]);
    if (schRes.status === "fulfilled") {
      setScholarships(schRes.value.scholarships ?? []);
    } else {
      onNotice({ kind: "error", text: getApiErrorMessage(schRes.reason) });
    }
    if (appsRes.status === "fulfilled") {
      setApplications(appsRes.value.applications ?? []);
    }
    setLoading(false);
  }, [onNotice]);

  useEffect(() => {
    const t = window.setTimeout(() => {
      void loadData();
    }, 0);
    return () => window.clearTimeout(t);
  }, [loadData]);

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      const years = newSch.eligible_years
        .split(",")
        .map((s) => Number(s.trim()))
        .filter((n) => !Number.isNaN(n) && n >= 1 && n <= 6);
      const res = await scholarshipsApi.create({
        scholarship_id: newSch.scholarship_id.trim(),
        name: newSch.name.trim(),
        description: newSch.description.trim(),
        amount: Number(newSch.amount),
        minimum_percentage: Number(newSch.minimum_percentage),
        department: newSch.department.trim() || undefined,
        eligible_years: years,
      });
      onNotice({
        kind: "success",
        text: res.message || `Created scholarship ${newSch.scholarship_id}.`,
      });
      setNewSch({
        scholarship_id: "",
        name: "",
        description: "",
        amount: "25000",
        minimum_percentage: "75",
        department: "CSE",
        eligible_years: "2,3,4",
      });
      await loadData();
    } catch (err) {
      onNotice({ kind: "error", text: getApiErrorMessage(err) });
    }
  };

  const handleCheckEligibility = async () => {
    if (!eligStudentId.trim()) return;
    try {
      const res = await scholarshipsApi.checkEligibility({
        student_id: eligStudentId.trim(),
        scholarship_id: eligSchId.trim() || undefined,
      });
      setEligResult(JSON.stringify(res, null, 2));
    } catch (err) {
      onNotice({ kind: "error", text: getApiErrorMessage(err) });
    }
  };

  const handleApply = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      const res = await scholarshipsApi.apply({
        student_id: applyStudentId.trim(),
        scholarship_id: applySchId.trim(),
      });
      onNotice({
        kind: "success",
        text:
          res.message ||
          `Submitted scholarship application ${res.application_id || ""}.`,
      });
      await loadData();
    } catch (err) {
      onNotice({ kind: "error", text: getApiErrorMessage(err) });
    }
  };

  const paged = scholarships.slice(
    (page - 1) * MODULE_PAGE_SIZE,
    page * MODULE_PAGE_SIZE
  );

  return (
    <div className="space-y-5">
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        {hasPermission("scholarship:create") && (
          <form
            onSubmit={handleCreate}
            className="rounded-2xl border border-[#1E3A5F] bg-[#102440] p-4 space-y-2.5 text-xs"
          >
            <h3 className="text-sm font-semibold text-[#F8FAFC]">
              Create Scholarship Program
            </h3>
            <div className="grid grid-cols-2 gap-2">
              <input
                type="text"
                required
                value={newSch.scholarship_id}
                onChange={(e) =>
                  setNewSch({ ...newSch, scholarship_id: e.target.value })
                }
                placeholder="ID (e.g. SCH205)"
                className="rounded-xl border border-[#1E3A5F] bg-[#071426] px-3 py-2 text-[#F8FAFC]"
              />
              <input
                type="text"
                required
                value={newSch.name}
                onChange={(e) => setNewSch({ ...newSch, name: e.target.value })}
                placeholder="Scholarship Name"
                className="rounded-xl border border-[#1E3A5F] bg-[#071426] px-3 py-2 text-[#F8FAFC]"
              />
              <input
                type="number"
                min={1}
                required
                value={newSch.amount}
                onChange={(e) =>
                  setNewSch({ ...newSch, amount: e.target.value })
                }
                placeholder="Amount"
                className="rounded-xl border border-[#1E3A5F] bg-[#071426] px-3 py-2 text-[#F8FAFC]"
              />
              <input
                type="number"
                min={0}
                max={100}
                required
                value={newSch.minimum_percentage}
                onChange={(e) =>
                  setNewSch({ ...newSch, minimum_percentage: e.target.value })
                }
                placeholder="Min %"
                className="rounded-xl border border-[#1E3A5F] bg-[#071426] px-3 py-2 text-[#F8FAFC]"
              />
            </div>
            <input
              type="text"
              required
              value={newSch.description}
              onChange={(e) =>
                setNewSch({ ...newSch, description: e.target.value })
              }
              placeholder="Eligibility & scholarship description"
              className="w-full rounded-xl border border-[#1E3A5F] bg-[#071426] px-3 py-2 text-[#F8FAFC]"
            />
            <div className="flex gap-2">
              <input
                type="text"
                value={newSch.department}
                onChange={(e) =>
                  setNewSch({ ...newSch, department: e.target.value })
                }
                placeholder="Department (optional)"
                className="flex-1 rounded-xl border border-[#1E3A5F] bg-[#071426] px-3 py-2 text-[#F8FAFC]"
              />
              <input
                type="text"
                value={newSch.eligible_years}
                onChange={(e) =>
                  setNewSch({ ...newSch, eligible_years: e.target.value })
                }
                placeholder="Years: 2,3"
                className="w-28 rounded-xl border border-[#1E3A5F] bg-[#071426] px-3 py-2 text-[#F8FAFC]"
              />
              <button
                type="submit"
                className="rounded-xl bg-gradient-to-r from-[#3B82F6] to-[#2563EB] px-4 py-2 font-semibold text-[#F8FAFC] cursor-pointer"
              >
                Create
              </button>
            </div>
          </form>
        )}

        <div className="rounded-2xl border border-[#1E3A5F] bg-[#102440] p-4 space-y-3 text-xs">
          <h3 className="text-sm font-semibold text-[#F8FAFC]">
            Check Eligibility & Apply
          </h3>
          <div className="flex flex-wrap gap-2">
            <input
              type="text"
              value={eligStudentId}
              onChange={(e) => setEligStudentId(e.target.value)}
              placeholder="Student ID"
              className="flex-1 rounded-xl border border-[#1E3A5F] bg-[#071426] px-3 py-2 text-[#F8FAFC]"
            />
            <input
              type="text"
              value={eligSchId}
              onChange={(e) => setEligSchId(e.target.value)}
              placeholder="Scholarship ID (optional)"
              className="flex-1 rounded-xl border border-[#1E3A5F] bg-[#071426] px-3 py-2 text-[#F8FAFC]"
            />
            <button
              type="button"
              onClick={() => void handleCheckEligibility()}
              className="rounded-xl border border-[#3B82F6]/50 bg-[#142B49] px-3 py-2 font-medium text-[#F8FAFC] cursor-pointer"
            >
              Check
            </button>
          </div>
          {eligResult && (
            <pre className="max-h-24 overflow-auto rounded-lg border border-[#1E3A5F] bg-[#071426] p-2 font-mono text-[10px] text-[#93C5FD]">
              {eligResult}
            </pre>
          )}
          <form onSubmit={handleApply} className="flex flex-wrap gap-2 pt-1 border-t border-[#1E3A5F]">
            <input
              type="text"
              required
              value={applyStudentId}
              onChange={(e) => setApplyStudentId(e.target.value)}
              placeholder="Applicant Student ID"
              className="flex-1 rounded-xl border border-[#1E3A5F] bg-[#071426] px-3 py-2 text-[#F8FAFC]"
            />
            <input
              type="text"
              required
              value={applySchId}
              onChange={(e) => setApplySchId(e.target.value)}
              placeholder="Scholarship ID"
              className="flex-1 rounded-xl border border-[#1E3A5F] bg-[#071426] px-3 py-2 text-[#F8FAFC]"
            />
            <button
              type="submit"
              className="rounded-xl bg-[#2563EB] px-4 py-2 font-semibold text-[#F8FAFC] cursor-pointer"
            >
              Apply
            </button>
          </form>
        </div>
      </div>

      {/* Scholarships List */}
      <div className="rounded-2xl border border-[#1E3A5F] bg-[#102440] overflow-hidden">
        <div className="px-4 py-3 border-b border-[#1E3A5F] text-sm font-semibold text-[#F8FAFC]">
          Scholarships ({scholarships.length})
        </div>
        {loading ? (
          <div className="p-4 text-xs text-[#A9BBD1]">Loading...</div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs border-collapse">
              <thead>
                <tr className="border-b border-[#1E3A5F] bg-[#0B1B32] font-mono text-[10px] uppercase text-[#A9BBD1]">
                  <th className="py-2.5 px-4">ID</th>
                  <th className="py-2.5 px-4">Name</th>
                  <th className="py-2.5 px-4">Amount</th>
                  <th className="py-2.5 px-4">Min %</th>
                  <th className="py-2.5 px-4 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#1E3A5F]/65">
                {paged.map((sch) => (
                  <tr key={sch.scholarship_id} className="hover:bg-[#142B49]/45">
                    <td className="py-2.5 px-4 font-mono text-[#60A5FA]">
                      {sch.scholarship_id}
                    </td>
                    <td className="py-2.5 px-4 font-medium text-[#F8FAFC]">
                      {sch.name}
                    </td>
                    <td className="py-2.5 px-4">{sch.amount}</td>
                    <td className="py-2.5 px-4">{sch.minimum_percentage}%</td>
                    <td className="py-2.5 px-4 text-right">
                      {hasPermission("scholarship:delete") && (
                        <button
                          type="button"
                          onClick={() =>
                            onRequestApprovalAction({
                              title: `Delete Scholarship ${sch.scholarship_id}`,
                              description:
                                "Deletion requires an approved human approval record.",
                              defaultCommand: `Delete scholarship ${sch.scholarship_id}`,
                              confirmLabel: "Execute Approved Delete",
                              onExecute: async (aid, cmd) => {
                                const res = await scholarshipsApi.delete(
                                  sch.scholarship_id,
                                  { approvalId: aid, approvalCommand: cmd }
                                );
                                onNotice({
                                  kind: "success",
                                  text: res.message || "Scholarship deleted.",
                                });
                                await loadData();
                              },
                            })
                          }
                          className="inline-flex items-center gap-1 rounded-lg border border-red-400/45 bg-red-950/35 px-2.5 py-1 text-[11px] text-red-200 cursor-pointer"
                        >
                          <Trash2 className="w-3 h-3" />
                          <span>Delete</span>
                        </button>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
        <PaginationControls
          page={page}
          totalItems={scholarships.length}
          onPageChange={setPage}
        />
      </div>

      {/* Scholarship Applications */}
      <div className="rounded-2xl border border-[#1E3A5F] bg-[#102440] overflow-hidden">
        <div className="px-4 py-3 border-b border-[#1E3A5F] text-sm font-semibold text-[#F8FAFC]">
          Scholarship Applications ({applications.length})
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs border-collapse">
            <thead>
              <tr className="border-b border-[#1E3A5F] bg-[#0B1B32] font-mono text-[10px] uppercase text-[#A9BBD1]">
                <th className="py-2.5 px-4">Application ID</th>
                <th className="py-2.5 px-4">Student</th>
                <th className="py-2.5 px-4">Scholarship</th>
                <th className="py-2.5 px-4">Status</th>
                <th className="py-2.5 px-4 text-right">Workflow</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#1E3A5F]/65">
              {applications.slice(0, 10).map((app) => (
                <tr key={app.application_id}>
                  <td className="py-2.5 px-4 font-mono text-[#60A5FA]">
                    {app.application_id}
                  </td>
                  <td className="py-2.5 px-4">{app.student_id}</td>
                  <td className="py-2.5 px-4">{app.scholarship_id}</td>
                  <td className="py-2.5 px-4 font-mono">{app.status}</td>
                  <td className="py-2.5 px-4 text-right space-x-2">
                    {hasPermission("scholarship:update") && (
                      <button
                        type="button"
                        onClick={() =>
                          onRequestApprovalAction({
                            title: `Approve Application ${app.application_id}`,
                            description:
                              "Approving a scholarship application requires verified approval.",
                            defaultCommand: `Approve scholarship application ${app.application_id}`,
                            confirmLabel: "Approve With Approval ID",
                            onExecute: async (aid, cmd) => {
                              const res =
                                await scholarshipsApi.updateApplicationStatus(
                                  app.application_id,
                                  "APPROVED",
                                  { approvalId: aid, approvalCommand: cmd }
                                );
                              onNotice({
                                kind: "success",
                                text: res.message || "Application approved.",
                              });
                              await loadData();
                            },
                          })
                        }
                        className="inline-flex items-center gap-1 rounded-lg border border-[#3B82F6]/50 bg-[#142B49] px-2.5 py-1 text-[11px] text-[#F8FAFC] cursor-pointer"
                      >
                        <CheckCircle2 className="w-3 h-3 text-[#60A5FA]" />
                        <span>Approve (Gated)</span>
                      </button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}

// ---------------------------------------------------------------------------
// 3. ATTENDANCE MANAGEMENT TAB
// ---------------------------------------------------------------------------

export function AttendanceModulePanel({
  onNotice,
  onRequestApprovalAction,
}: PanelCommonProps) {
  const { hasPermission } = useAuth();
  const [records, setRecords] = useState<AttendanceRecordItem[]>([]);
  const [summary, setSummary] = useState<AttendanceSummaryResponse | null>(
    null
  );
  const [deptFilter, setDeptFilter] = useState("");
  const [threshold, setThreshold] = useState("75");
  const [condition, setCondition] = useState<"below" | "above" | "equal">(
    "below"
  );
  const [form, setForm] = useState({
    student_id: "",
    student_name: "",
    department: "CSE",
    attendance_percentage: "80",
  });
  const [editingId, setEditingId] = useState<string | null>(null);

  const loadAttendance = useCallback(async () => {
    const th = Number(threshold || 75);
    const [listRes, sumRes] = await Promise.allSettled([
      attendanceApi.search({
        department: deptFilter || undefined,
        threshold: th,
        condition,
      }),
      attendanceApi.summary({
        department: deptFilter || undefined,
        low_threshold: th,
      }),
    ]);
    if (listRes.status === "fulfilled") {
      setRecords(listRes.value.students ?? []);
    } else {
      onNotice({ kind: "error", text: getApiErrorMessage(listRes.reason) });
    }
    if (sumRes.status === "fulfilled") {
      setSummary(sumRes.value);
    }
  }, [condition, deptFilter, onNotice, threshold]);

  useEffect(() => {
    const t = window.setTimeout(() => {
      void loadAttendance();
    }, 0);
    return () => window.clearTimeout(t);
  }, [loadAttendance]);

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      const pct = Number(form.attendance_percentage);
      if (editingId) {
        const res = await attendanceApi.update(editingId, {
          student_name: form.student_name.trim(),
          department: form.department.trim(),
          attendance_percentage: pct,
        });
        onNotice({
          kind: "success",
          text: res.message || `Updated attendance for ${editingId}.`,
        });
        setEditingId(null);
      } else {
        const res = await attendanceApi.add({
          student_id: form.student_id.trim(),
          student_name: form.student_name.trim(),
          department: form.department.trim(),
          attendance_percentage: pct,
        });
        onNotice({
          kind: "success",
          text: res.message || `Added attendance for ${form.student_id}.`,
        });
      }
      setForm({
        student_id: "",
        student_name: "",
        department: "CSE",
        attendance_percentage: "80",
      });
      await loadAttendance();
    } catch (err) {
      onNotice({ kind: "error", text: getApiErrorMessage(err) });
    }
  };

  return (
    <div className="space-y-5">
      {summary && (
        <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 text-xs">
          <div className="rounded-2xl border border-[#1E3A5F] bg-[#102440] p-4">
            <span className="font-mono text-[10px] text-[#A9BBD1] uppercase">
              Total Tracked Students
            </span>
            <p className="mt-1 text-2xl font-bold text-[#F8FAFC]">
              {summary.total_students}
            </p>
          </div>
          <div className="rounded-2xl border border-[#1E3A5F] bg-[#102440] p-4">
            <span className="font-mono text-[10px] text-[#A9BBD1] uppercase">
              Average Attendance %
            </span>
            <p className="mt-1 text-2xl font-bold text-[#60A5FA]">
              {summary.average_attendance_percentage}%
            </p>
          </div>
          <div className="rounded-2xl border border-[#1E3A5F] bg-[#102440] p-4">
            <span className="font-mono text-[10px] text-[#A9BBD1] uppercase">
              Below {summary.threshold}% Threshold
            </span>
            <p className="mt-1 text-2xl font-bold text-[#F8FAFC]">
              {summary.low_attendance_count}
            </p>
          </div>
        </div>
      )}

      {hasPermission("attendance:create") && (
        <form
          onSubmit={handleSave}
          className="rounded-2xl border border-[#1E3A5F] bg-[#102440] p-4 grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-2.5 text-xs"
        >
          <input
            type="text"
            required
            disabled={Boolean(editingId)}
            value={form.student_id}
            onChange={(e) => setForm({ ...form, student_id: e.target.value })}
            placeholder="Student ID"
            className="rounded-xl border border-[#1E3A5F] bg-[#071426] px-3 py-2 text-[#F8FAFC] disabled:opacity-60"
          />
          <input
            type="text"
            required
            value={form.student_name}
            onChange={(e) => setForm({ ...form, student_name: e.target.value })}
            placeholder="Student Name"
            className="rounded-xl border border-[#1E3A5F] bg-[#071426] px-3 py-2 text-[#F8FAFC]"
          />
          <input
            type="text"
            required
            value={form.department}
            onChange={(e) => setForm({ ...form, department: e.target.value })}
            placeholder="Department"
            className="rounded-xl border border-[#1E3A5F] bg-[#071426] px-3 py-2 text-[#F8FAFC]"
          />
          <input
            type="number"
            min={0}
            max={100}
            step={0.1}
            required
            value={form.attendance_percentage}
            onChange={(e) =>
              setForm({ ...form, attendance_percentage: e.target.value })
            }
            placeholder="Percentage"
            className="rounded-xl border border-[#1E3A5F] bg-[#071426] px-3 py-2 text-[#F8FAFC]"
          />
          <button
            type="submit"
            className="rounded-xl bg-gradient-to-r from-[#3B82F6] to-[#2563EB] px-4 py-2 font-semibold text-[#F8FAFC] cursor-pointer"
          >
            {editingId ? "Update Record" : "Add Attendance"}
          </button>
        </form>
      )}

      {/* Search Filters */}
      <div className="rounded-2xl border border-[#1E3A5F] bg-[#102440] p-4 flex flex-wrap gap-2.5 text-xs items-center">
        <input
          type="text"
          value={deptFilter}
          onChange={(e) => setDeptFilter(e.target.value)}
          placeholder="Department filter"
          className="rounded-xl border border-[#1E3A5F] bg-[#071426] px-3 py-1.5 text-[#F8FAFC]"
        />
        <select
          value={condition}
          onChange={(e) =>
            setCondition(e.target.value as "below" | "above" | "equal")
          }
          className="rounded-xl border border-[#1E3A5F] bg-[#0B1B32] px-3 py-1.5 text-[#F8FAFC]"
        >
          <option value="below">Below Threshold</option>
          <option value="above">Above Threshold</option>
          <option value="equal">Equal To</option>
        </select>
        <input
          type="number"
          min={0}
          max={100}
          value={threshold}
          onChange={(e) => setThreshold(e.target.value)}
          className="w-24 rounded-xl border border-[#1E3A5F] bg-[#071426] px-3 py-1.5 text-[#F8FAFC]"
        />
        <button
          type="button"
          onClick={() => void loadAttendance()}
          className="rounded-xl border border-[#3B82F6]/50 bg-[#142B49] px-3 py-1.5 font-medium text-[#F8FAFC] cursor-pointer"
        >
          Filter
        </button>
      </div>

      {/* Records Table */}
      <div className="rounded-2xl border border-[#1E3A5F] bg-[#102440] overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs border-collapse">
            <thead>
              <tr className="border-b border-[#1E3A5F] bg-[#0B1B32] font-mono text-[10px] uppercase text-[#A9BBD1]">
                <th className="py-3 px-4">Student ID</th>
                <th className="py-3 px-4">Name</th>
                <th className="py-3 px-4">Department</th>
                <th className="py-3 px-4">Attendance %</th>
                <th className="py-3 px-4 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#1E3A5F]/65">
              {records.map((rec) => (
                <tr key={rec.student_id}>
                  <td className="py-3 px-4 font-mono text-[#60A5FA]">
                    {rec.student_id}
                  </td>
                  <td className="py-3 px-4 font-medium text-[#F8FAFC]">
                    {rec.student_name}
                  </td>
                  <td className="py-3 px-4">{rec.department}</td>
                  <td className="py-3 px-4 font-mono">
                    {rec.attendance_percentage}%
                  </td>
                  <td className="py-3 px-4 text-right space-x-2">
                    {hasPermission("attendance:update") && (
                      <button
                        type="button"
                        onClick={() => {
                          setEditingId(rec.student_id);
                          setForm({
                            student_id: rec.student_id,
                            student_name: rec.student_name,
                            department: rec.department,
                            attendance_percentage: String(
                              rec.attendance_percentage
                            ),
                          });
                        }}
                        className="rounded-lg border border-[#1E3A5F] bg-[#0B1B32] px-2.5 py-1 text-[11px] text-[#F8FAFC] cursor-pointer"
                      >
                        Edit
                      </button>
                    )}
                    {hasPermission("attendance:delete") && (
                      <button
                        type="button"
                        onClick={() =>
                          onRequestApprovalAction({
                            title: `Delete Attendance ${rec.student_id}`,
                            description:
                              "Attendance record removal requires approval.",
                            defaultCommand: `Delete attendance ${rec.student_id}`,
                            confirmLabel: "Execute Approved Delete",
                            onExecute: async (aid, cmd) => {
                              const res = await attendanceApi.delete(
                                rec.student_id,
                                { approvalId: aid, approvalCommand: cmd }
                              );
                              onNotice({
                                kind: "success",
                                text:
                                  res.message || "Attendance record deleted.",
                              });
                              await loadAttendance();
                            },
                          })
                        }
                        className="rounded-lg border border-red-400/45 bg-red-950/35 px-2.5 py-1 text-[11px] text-red-200 cursor-pointer"
                      >
                        Delete
                      </button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}

// ---------------------------------------------------------------------------
// 4. ADMISSION MANAGEMENT TAB
// ---------------------------------------------------------------------------

export function AdmissionModulePanel({
  onNotice,
  onRequestApprovalAction,
}: PanelCommonProps) {
  const { hasPermission } = useAuth();
  const [applications, setApplications] = useState<AdmissionRecord[]>([]);
  const [statusFilter, setStatusFilter] = useState("");
  const [programFilter, setProgramFilter] = useState("");
  const [form, setForm] = useState({
    applicant_name: "",
    email: "",
    phone: "",
    program: "B.Tech CSE",
    academic_year: "2026-2027",
  });

  const loadAdmissions = useCallback(async () => {
    try {
      const res = await admissionsApi.list({
        status: statusFilter || undefined,
        program: programFilter || undefined,
      });
      setApplications(res.applications ?? []);
    } catch (err) {
      onNotice({ kind: "error", text: getApiErrorMessage(err) });
    }
  }, [onNotice, programFilter, statusFilter]);

  useEffect(() => {
    const t = window.setTimeout(() => {
      void loadAdmissions();
    }, 0);
    return () => window.clearTimeout(t);
  }, [loadAdmissions]);

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      const res = await admissionsApi.create(form);
      onNotice({
        kind: "success",
        text:
          res.message ||
          `Admission application ${res.application_id || ""} submitted.`,
      });
      setForm({
        applicant_name: "",
        email: "",
        phone: "",
        program: "B.Tech CSE",
        academic_year: "2026-2027",
      });
      await loadAdmissions();
    } catch (err) {
      onNotice({ kind: "error", text: getApiErrorMessage(err) });
    }
  };

  return (
    <div className="space-y-5">
      {hasPermission("admission:create") && (
        <form
          onSubmit={handleCreate}
          className="rounded-2xl border border-[#1E3A5F] bg-[#102440] p-4 grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-6 gap-2.5 text-xs"
        >
          <input
            type="text"
            required
            value={form.applicant_name}
            onChange={(e) =>
              setForm({ ...form, applicant_name: e.target.value })
            }
            placeholder="Applicant Name"
            className="rounded-xl border border-[#1E3A5F] bg-[#071426] px-3 py-2 text-[#F8FAFC]"
          />
          <input
            type="email"
            required
            value={form.email}
            onChange={(e) => setForm({ ...form, email: e.target.value })}
            placeholder="Email"
            className="rounded-xl border border-[#1E3A5F] bg-[#071426] px-3 py-2 text-[#F8FAFC]"
          />
          <input
            type="text"
            required
            value={form.phone}
            onChange={(e) => setForm({ ...form, phone: e.target.value })}
            placeholder="Phone"
            className="rounded-xl border border-[#1E3A5F] bg-[#071426] px-3 py-2 text-[#F8FAFC]"
          />
          <input
            type="text"
            required
            value={form.program}
            onChange={(e) => setForm({ ...form, program: e.target.value })}
            placeholder="Program"
            className="rounded-xl border border-[#1E3A5F] bg-[#071426] px-3 py-2 text-[#F8FAFC]"
          />
          <input
            type="text"
            required
            value={form.academic_year}
            onChange={(e) =>
              setForm({ ...form, academic_year: e.target.value })
            }
            placeholder="Academic Year"
            className="rounded-xl border border-[#1E3A5F] bg-[#071426] px-3 py-2 text-[#F8FAFC]"
          />
          <button
            type="submit"
            className="rounded-xl bg-gradient-to-r from-[#3B82F6] to-[#2563EB] px-4 py-2 font-semibold text-[#F8FAFC] cursor-pointer"
          >
            Submit Admission
          </button>
        </form>
      )}

      <div className="rounded-2xl border border-[#1E3A5F] bg-[#102440] p-4 flex flex-wrap gap-2.5 text-xs">
        <select
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
          className="rounded-xl border border-[#1E3A5F] bg-[#0B1B32] px-3 py-1.5 text-[#F8FAFC]"
        >
          <option value="">All Statuses</option>
          <option value="PENDING">PENDING</option>
          <option value="SUBMITTED">SUBMITTED</option>
          <option value="UNDER_REVIEW">UNDER_REVIEW</option>
          <option value="APPROVED">APPROVED</option>
          <option value="REJECTED">REJECTED</option>
        </select>
        <input
          type="text"
          value={programFilter}
          onChange={(e) => setProgramFilter(e.target.value)}
          placeholder="Filter by program"
          className="rounded-xl border border-[#1E3A5F] bg-[#071426] px-3 py-1.5 text-[#F8FAFC]"
        />
        <button
          type="button"
          onClick={() => void loadAdmissions()}
          className="rounded-xl border border-[#3B82F6]/50 bg-[#142B49] px-3 py-1.5 font-medium text-[#F8FAFC] cursor-pointer"
        >
          Filter
        </button>
      </div>

      <div className="rounded-2xl border border-[#1E3A5F] bg-[#102440] overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs border-collapse">
            <thead>
              <tr className="border-b border-[#1E3A5F] bg-[#0B1B32] font-mono text-[10px] uppercase text-[#A9BBD1]">
                <th className="py-3 px-4">Application ID</th>
                <th className="py-3 px-4">Applicant</th>
                <th className="py-3 px-4">Program / Year</th>
                <th className="py-3 px-4">Status</th>
                <th className="py-3 px-4 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#1E3A5F]/65">
              {applications.map((app) => (
                <tr key={app.application_id}>
                  <td className="py-3 px-4 font-mono text-[#60A5FA]">
                    {app.application_id}
                  </td>
                  <td className="py-3 px-4 font-medium text-[#F8FAFC]">
                    {app.applicant_name}
                  </td>
                  <td className="py-3 px-4">
                    {app.program} ({app.academic_year})
                  </td>
                  <td className="py-3 px-4 font-mono">{app.status}</td>
                  <td className="py-3 px-4 text-right space-x-2 whitespace-nowrap">
                    {hasPermission("admission:update") && (
                      <button
                        type="button"
                        onClick={() =>
                          onRequestApprovalAction({
                            title: `Approve Admission ${app.application_id}`,
                            description:
                              "Approving an admission requires a verified backend approval.",
                            defaultCommand: `Approve admission application ${app.application_id}`,
                            confirmLabel: "Approve Admission",
                            onExecute: async (aid, cmd) => {
                              const res = await admissionsApi.updateStatus(
                                app.application_id,
                                "APPROVED",
                                { approvalId: aid, approvalCommand: cmd }
                              );
                              onNotice({
                                kind: "success",
                                text:
                                  res.message || "Admission status approved.",
                              });
                              await loadAdmissions();
                            },
                          })
                        }
                        className="rounded-lg border border-[#3B82F6]/50 bg-[#142B49] px-2.5 py-1 text-[11px] text-[#F8FAFC] cursor-pointer"
                      >
                        Approve (Gated)
                      </button>
                    )}
                    {hasPermission("admission:delete") && (
                      <button
                        type="button"
                        onClick={() =>
                          onRequestApprovalAction({
                            title: `Delete Admission ${app.application_id}`,
                            description:
                              "Deleting an admission record requires human approval.",
                            defaultCommand: `Delete admission application ${app.application_id}`,
                            confirmLabel: "Execute Approved Delete",
                            onExecute: async (aid, cmd) => {
                              const res = await admissionsApi.delete(
                                app.application_id,
                                { approvalId: aid, approvalCommand: cmd }
                              );
                              onNotice({
                                kind: "success",
                                text:
                                  res.message ||
                                  "Admission application deleted.",
                              });
                              await loadAdmissions();
                            },
                          })
                        }
                        className="rounded-lg border border-red-400/45 bg-red-950/35 px-2.5 py-1 text-[11px] text-red-200 cursor-pointer"
                      >
                        Delete
                      </button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}

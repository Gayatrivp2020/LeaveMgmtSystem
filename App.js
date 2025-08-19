import React, { useEffect, useState } from "react";
import axios from "axios";

export default function App() {
  const backend = "http://127.0.0.1:5000";

  const [employee, setEmployee] = useState({ name: "", email: "", department: "", joining_date: "" });
  const [leave, setLeave] = useState({ employee_id: "", start_date: "", end_date: "" });
  const [employees, setEmployees] = useState([]);
  const [requests, setRequests] = useState([]);
  const [message, setMessage] = useState("");
  const [balance, setBalance] = useState(null);

  const load = async () => {
    try {
      const [es, rs] = await Promise.all([
        axios.get(`${backend}/employees`),
        axios.get(`${backend}/leave/requests`)
      ]);
      setEmployees(es.data);
      setRequests(rs.data);
    } catch {
      setMessage("Failed to load data");
    }
  };

  useEffect(() => { load(); }, []);

  const addEmployee = async () => {
    setMessage("");
    try {
      const res = await axios.post(`${backend}/employees`, employee);
      setMessage(`${res.data.message} | ID: ${res.data.employee_id}`);
      setEmployee({ name: "", email: "", department: "", joining_date: "" });
      await load();
    } catch (err) {
      setMessage(err.response?.data?.error || "Error adding employee");
    }
  };

  const applyLeave = async () => {
    setMessage("");
    try {
      const res = await axios.post(`${backend}/leave/apply`, {
        ...leave,
        employee_id: leave.employee_id ? Number(leave.employee_id) : ""
      });
      setMessage(res.data.message);
      setLeave({ employee_id: "", start_date: "", end_date: "" });
      await load();
    } catch (err) {
      setMessage(err.response?.data?.error || "Error applying leave");
    }
  };

  const act = async (id, action) => {
    setMessage("");
    try {
      const res = await axios.post(`${backend}/leave/action`, { leave_id: id, action });
      setMessage(res.data.message);
      await load();
    } catch (err) {
      setMessage(err.response?.data?.error || "Error updating leave");
    }
  };

  const getBalance = async (empId) => {
    setMessage("");
    setBalance(null);
    try {
      const res = await axios.get(`${backend}/employees/${empId}/leave-balance`);
      setBalance(res.data.leave_balance);
      setMessage("Balance fetched");
    } catch (err) {
      setMessage(err.response?.data?.error || "Error fetching balance");
    }
  };

  const Card = ({ title, children }) => (
    <div style={{ background: "#fff", borderRadius: 12, padding: 16, boxShadow: "0 5px 16px rgba(0,0,0,.08)", marginBottom: 16 }}>
      <h2 style={{ marginTop: 0 }}>{title}</h2>
      {children}
    </div>
  );

  const input = {
    padding: 10, border: "1px solid #ddd", borderRadius: 8, marginRight: 8, marginBottom: 8
  };
  const btn = (bg="#4f46e5") => ({
    background: bg, color: "#fff", border: "none", padding: "10px 14px", borderRadius: 8, cursor: "pointer", marginRight: 8
  });

  return (
    <div style={{ minHeight: "100vh", background: "#f5f7fb", padding: 24, fontFamily: "system-ui, Arial" }}>
      <div style={{ maxWidth: 1100, margin: "0 auto" }}>
        <h1 style={{ textAlign: "center", color: "#1f2937" }}>🚀 Leave Management System</h1>

        {/* Add Employee */}
        <Card title="👤 Add Employee">
          <div>
            <input style={input} placeholder="Name" value={employee.name} onChange={e => setEmployee({ ...employee, name: e.target.value })} />
            <input style={input} placeholder="Email" value={employee.email} onChange={e => setEmployee({ ...employee, email: e.target.value })} />
            <input style={input} placeholder="Department" value={employee.department} onChange={e => setEmployee({ ...employee, department: e.target.value })} />
            <input style={input} type="date" value={employee.joining_date} onChange={e => setEmployee({ ...employee, joining_date: e.target.value })} />
            <button style={btn()} onClick={addEmployee}>Add Employee</button>
          </div>
        </Card>

        {/* Employees */}
        <Card title="📋 Employees">
          <div style={{ display: "flex", gap: 12, alignItems: "center", marginBottom: 12 }}>
            <select style={input} value={leave.employee_id} onChange={e => setLeave({ ...leave, employee_id: e.target.value })}>
              <option value="">Select for actions</option>
              {employees.map(e => <option key={e.id} value={e.id}>{e.name} (ID {e.id})</option>)}
            </select>
            <button style={btn("#059669")} onClick={() => leave.employee_id && getBalance(leave.employee_id)}>Check Balance</button>
            {balance !== null && <span><b>Balance:</b> {balance} days</span>}
          </div>

          <ul style={{ margin: 0, paddingLeft: 18 }}>
            {employees.map(e => (
              <li key={e.id} style={{ marginBottom: 6 }}>
                <b>{e.name}</b> — {e.department} — {e.email} — Joined: {e.joining_date} — ID: {e.id}
              </li>
            ))}
          </ul>
        </Card>

        {/* Apply Leave */}
        <Card title="📝 Apply Leave">
          <div>
            <select style={input} value={leave.employee_id} onChange={e => setLeave({ ...leave, employee_id: e.target.value })}>
              <option value="">Select Employee</option>
              {employees.map(e => <option key={e.id} value={e.id}>{e.name} (ID {e.id})</option>)}
            </select>
            <input style={input} type="date" value={leave.start_date} onChange={e => setLeave({ ...leave, start_date: e.target.value })} />
            <input style={input} type="date" value={leave.end_date} onChange={e => setLeave({ ...leave, end_date: e.target.value })} />
            <button style={btn("#10b981")} onClick={applyLeave}>Apply Leave</button>
          </div>
        </Card>

        {/* Requests */}
        <Card title="📌 Leave Requests">
          <ul style={{ margin: 0, paddingLeft: 18 }}>
            {requests.map(r => (
              <li key={r.id} style={{ marginBottom: 10 }}>
                #{r.id} — <b>{r.employee_name}</b> (ID {r.employee_id}) | {r.start_date} → {r.end_date} | {" "}
                <span style={{
                  fontWeight: 700,
                  color: r.status === "Approved" ? "#059669" : r.status === "Rejected" ? "#dc2626" : "#ca8a04"
                }}>
                  {r.status}
                </span>
                {r.status === "Pending" && (
                  <>
                    <button style={btn("#2563eb")} onClick={() => act(r.id, "Approve")}>Approve</button>
                    <button style={btn("#dc2626")} onClick={() => act(r.id, "Reject")}>Reject</button>
                  </>
                )}
              </li>
            ))}
          </ul>
        </Card>

        {/* Messages */}
        {message && <div style={{ background: "#fef3c7", color: "#92400e", padding: 12, borderRadius: 8 }}>{message}</div>}
      </div>
    </div>
  );
}

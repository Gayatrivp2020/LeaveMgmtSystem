# 🚀 Leave Management System (MVP)

MVP Leave Management System for a startup with ~50 employees.  
**Features**:  
- ➕ Add Employees  
- 📝 Apply, Approve, Reject Leave Requests  
- 📊 Track Leave Balance  

---

## ⚙️ Setup

### Backend
```bash
cd backend
pip install -r requirements.txt
python app.py



###Frontend
cd frontend
npm install
npm start


API Endpoints

➕ Add Employee

POST /employees

{
  "name": "Alice",
  "email": "alice@corp.com",
  "department": "HR",
  "joining_date": "2025-01-01"
}


✅ Response:

{ "employee_id": 1, "message": "Employee added successfully!" }

📅 Apply Leave

POST /leave/apply

{
  "employee_id": 1,
  "start_date": "2025-01-10",
  "end_date": "2025-01-12"
}


✅ Response:

{ "message": "Leave applied successfully!", "days": 3 }


🟢 Approve / 🔴 Reject Leave

POST /leave/action

{ "leave_id": 1, "action": "Approve" }

📊 Leave Balance

GET /employees/1/leave-balance
✅ Response:

{ "employee_id": 1, "leave_balance": 17 }


Edge Cases

Leave before joining date

End date before start date

Exceeding available balance

Overlapping leave requests

Employee not found






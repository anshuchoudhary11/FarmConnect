# 🌾 FarmConnect — Farmer Land Management System
## भारत सरकार कृषि प्रबंधन प्रणाली

**Flask + MySQL | Full-Stack | Role-Based | Auto Scheme Eligibility**

---

## ⚡ KEY FEATURE: Automatic Scheme Eligibility Engine

The system **automatically checks** each farmer's eligibility for every government scheme using a **rule engine** (`app.py → evaluate_eligibility()`).

**How it works:**
1. Admins configure scheme rules (e.g. `income <= 200000`, `category IN sc,st`)
2. Rules are stored in the `scheme_rules` table with `field_name`, `operator`, `value`
3. On farmer login, the engine fetches their profile + land data
4. Each scheme's rules are evaluated against the farmer's actual data in real time
5. Farmers see ✅ **Eligible** / ❌ **Not Eligible** for every scheme with reasons
6. Farmers can only apply for schemes they are eligible for (enforced server-side too)

**Supported rule fields:** `income`, `land_area`, `category`, `land_holding_type`, `state`, `district`  
**Supported operators:** `=`, `>`, `<`, `>=`, `<=`, `IN` (comma-separated values)

---

## 📁 Project Structure

```
agrisync/
├── app.py                  ← Flask app + eligibility engine (evaluate_eligibility)
├── setup_db.py             ← DB initializer + seed data with rules
├── requirements.txt        ← Python packages
├── static/
│   ├── css/style.css       ← Full agricultural design system
│   └── js/main.js          ← API client, validation, utilities
└── templates/
    ├── index.html           ← Landing page
    ├── farmer_register.html ← 3-step registration
    ├── farmer_login.html    ← Aadhaar login
    ├── admin_login.html     ← Admin login
    ├── farmer_dashboard.html ← SPA: dashboard, profile, lands, crops, schemes, apps
    └── admin_dashboard.html  ← SPA: farmers, verification, schemes+rules, apps, logs
```

---

## ⚙️ Setup

### 1. Install Dependencies
```bash
pip install Flask Flask-MySQLdb Werkzeug mysql-connector-python mysqlclient
```

### 2. Configure MySQL

Edit both `app.py` and `setup_db.py`:
```python
MYSQL_PASSWORD = 'your_password'  # change this
```

### 3. Initialize Database
```bash
python setup_db.py
```
Creates all 11 tables + view + seeds demo data with scheme rules.

### 4. Run
```bash
python app.py
```
Open → **http://localhost:5000**

---

## 🔑 Demo Accounts

### 👨‍🌾 Farmers (Aadhaar | Password | Status)
| Aadhaar | Password | Status | Notes |
|---------|----------|--------|-------|
| 123456789012 | farmer123 | ✅ Verified | Income ₹80k, OBC, small |
| 234567890123 | farmer123 | ✅ Verified | Income ₹40k, SC, marginal |
| 345678901234 | farmer123 | ⏳ Pending | Income ₹130k, general |
| 456789012345 | farmer123 | ⏳ Pending | Income ₹32k, ST, marginal |

### 👨‍💼 Admins (Email | Password | Role)
| Email | Password | Role |
|-------|----------|------|
| admin.indore@agrisync.gov.in | Admin@123 | District Admin |
| admin.bhopal@agrisync.gov.in | Admin@123 | District Admin |
| super@agrisync.gov.in | Super@123 | Super Admin |

---

## 🌐 API Endpoints

| Method | URL | Description | Auth |
|--------|-----|-------------|------|
| POST | `/api/register` | Register farmer | Public |
| POST | `/api/login` | Farmer login | Public |
| POST | `/api/admin/login` | Admin login | Public |
| POST | `/api/logout` | Logout | Any |
| GET | `/api/session` | Session status | Any |
| GET | `/api/farmer/profile` | Get profile | Farmer |
| PUT | `/api/farmer/profile` | Update profile | Farmer |
| GET | `/api/farmer/dashboard` | Dashboard + eligible schemes | Farmer |
| **GET** | **`/api/farmer/check-eligibility`** | **All schemes with eligibility** | **Farmer** |
| GET | `/api/farmer/lands` | Land records | Farmer |
| POST | `/api/farmer/lands` | Add land | Farmer (verified) |
| DELETE | `/api/farmer/lands/<id>` | Delete land | Farmer |
| GET | `/api/farmer/crops` | Crops | Farmer |
| POST | `/api/farmer/crops` | Add crop | Farmer (verified) |
| DELETE | `/api/farmer/crops/<id>` | Delete crop | Farmer |
| POST | `/api/farmer/apply-scheme` | Apply (eligibility re-checked) | Farmer (verified) |
| GET | `/api/schemes` | All schemes | Public |
| GET | `/api/admin/farmers` | All farmers (filterable) | Admin |
| GET | `/api/admin/farmers/<id>` | Farmer detail | Admin |
| PUT | `/api/admin/verify/<id>` | Verify farmer | Admin |
| PUT | `/api/admin/reject/<id>` | Reject farmer | Admin |
| GET | `/api/admin/stats` | System statistics | Admin |
| POST | `/api/admin/schemes` | Add scheme + rules | Admin |
| GET | `/api/admin/scheme-rules/<id>` | Get scheme rules | Admin |
| GET | `/api/admin/applications` | All applications | Admin |
| PUT | `/api/admin/applications/<id>` | Approve/reject app | Admin |
| GET | `/api/admin/logs` | Activity logs | Admin |

---

## 🎨 Design

- **Colors:** Deep agricultural greens + earthy browns
- **Fonts:** DM Sans + Playfair Display + Noto Sans Devanagari
- **UI:** Sidebar layout, bilingual labels, large accessible buttons
- **UX:** Verification banners, eligibility badges, real-time scheme matching

---

## 🔒 Security Notes (for Production)

- Use environment variables for secrets
- Enable HTTPS/SSL
- Add Flask-Limiter for rate limiting
- Add CSRF protection (Flask-WTF)
- Replace demo OTP with real SMS gateway (Fast2SMS, MSG91)
- Integrate real Aadhaar verification via DigiLocker API

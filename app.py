"""
AgriSync – Farmer Land Management System
Flask + MySQL Full-Stack Application
"""
from flask import Flask, render_template, request, jsonify, session, redirect, url_for
from flask_mysqldb import MySQL
from werkzeug.security import generate_password_hash, check_password_hash
from functools import wraps
from datetime import date
import json

app = Flask(__name__)
app.secret_key = 'agrisync-secret-2024-india'

# ─── MySQL Configuration ───────────────────────────────
app.config['MYSQL_HOST']        = 'localhost'
app.config['MYSQL_USER']        = 'root'
app.config['MYSQL_PASSWORD']    = 'root'   # 
app.config['MYSQL_DB']          = 'agrisync'
app.config['MYSQL_CURSORCLASS'] = 'DictCursor'

mysql = MySQL(app)

# ══════════════════════════════════════════════════════
# HELPERS
# ══════════════════════════════════════════════════════
def log_activity(user_type, user_id, action):
    try:
        cur = mysql.connection.cursor()
        cur.execute(
            "INSERT INTO activity_logs (user_type, user_id, action) VALUES (%s,%s,%s)",
            (user_type, user_id, action)
        )
        mysql.connection.commit()
        cur.close()
    except Exception:
        pass


def farmer_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if session.get('user_type') != 'farmer':
            return jsonify({'error': 'Unauthorized'}), 401
        return f(*args, **kwargs)
    return decorated


def admin_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if session.get('user_type') != 'admin':
            return jsonify({'error': 'Unauthorized'}), 401
        return f(*args, **kwargs)
    return decorated


# ══════════════════════════════════════════════════════
# SCHEME ELIGIBILITY ENGINE  🔥 Core Feature
# ══════════════════════════════════════════════════════
def evaluate_eligibility(farmer, land_total, rules):
    """
    Evaluates scheme_rules against farmer data.
    Rules in the same logical_group are AND-ed.
    Different logical_groups are OR-ed.
    Returns (eligible: bool, reasons: list[str])
    """
    if not rules:
        return True, ['Open to all farmers']

    # Group rules by logical_group
    groups = {}
    for r in rules:
        g = r['logical_group']
        groups.setdefault(g, []).append(r)

    reasons = []

    def get_farmer_value(field_name):
        mapping = {
            'income':           float(farmer.get('income') or 0),
            'land_area':        float(land_total or 0),
            'state':            (farmer.get('state') or '').lower(),
            'district':         (farmer.get('district') or '').lower(),
            'category':         (farmer.get('category') or '').lower(),
            'land_holding_type': (farmer.get('land_holding_type') or '').lower(),
        }
        return mapping.get(field_name)

    def compare(farmer_val, op, rule_val):
        try:
            if op == '=':
                return str(farmer_val).lower() == str(rule_val).lower()
            elif op == 'IN':
                items = [x.strip().lower() for x in rule_val.split(',')]
                return str(farmer_val).lower() in items
            else:
                fv = float(farmer_val)
                rv = float(rule_val)
                if op == '>':  return fv > rv
                if op == '<':  return fv < rv
                if op == '>=': return fv >= rv
                if op == '<=': return fv <= rv
        except (TypeError, ValueError):
            return False
        return False

    group_results = []
    for grp_id, grp_rules in groups.items():
        grp_pass = True
        for r in grp_rules:
            fv = get_farmer_value(r['field_name'])
            if fv is None:
                grp_pass = False
                reasons.append(f"Missing data: {r['field_name']}")
                break
            passed = compare(fv, r['operator'], r['value'])
            if not passed:
                grp_pass = False
                reasons.append(
                    f"{r['field_name']} {r['operator']} {r['value']} "
                    f"(your value: {fv})"
                )
                break
        group_results.append(grp_pass)

    eligible = any(group_results)
    if eligible:
        reasons = ['You meet all eligibility criteria ✓']
    return eligible, reasons


# ══════════════════════════════════════════════════════
# PAGE ROUTES
# ══════════════════════════════════════════════════════
@app.route('/')
def index():
    return render_template('index.html')

@app.route('/farmer/register')
def farmer_register_page():
    return render_template('farmer_register.html')

@app.route('/farmer/login')
def farmer_login_page():
    return render_template('farmer_login.html')

@app.route('/admin/login')
def admin_login_page():
    return render_template('admin_login.html')

@app.route('/farmer/dashboard')
def farmer_dashboard_page():
    if session.get('user_type') != 'farmer':
        return redirect('/farmer/login')
    return render_template('farmer_dashboard.html')

@app.route('/admin/dashboard')
def admin_dashboard_page():
    if session.get('user_type') != 'admin':
        return redirect('/admin/login')
    return render_template('admin_dashboard.html')


# ══════════════════════════════════════════════════════
# AUTH APIs
# ══════════════════════════════════════════════════════
@app.route('/api/register', methods=['POST'])
def register():
    data = request.get_json()
    aadhaar = (data.get('aadhaar_number') or '').strip()
    if len(aadhaar) != 12 or not aadhaar.isdigit():
        return jsonify({'error': 'Aadhaar must be exactly 12 digits'}), 400

    cur = mysql.connection.cursor()
    cur.execute("SELECT farmer_id FROM farmers WHERE aadhaar_number=%s", (aadhaar,))
    if cur.fetchone():
        return jsonify({'error': 'Aadhaar number already registered'}), 400

    pw_hash = generate_password_hash(data['password'])
    cur.execute("""
        INSERT INTO farmers
          (full_name, aadhaar_number, phone, email, password_hash,
           address, district, state, pincode, income, category, land_holding_type)
        VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
    """, (
        data.get('full_name'), aadhaar,
        data.get('phone'), data.get('email', ''),
        pw_hash, data.get('address'), data.get('district'),
        data.get('state'), data.get('pincode'),
        data.get('income') or None,
        data.get('category', 'general'),
        data.get('land_holding_type', 'small')
    ))
    mysql.connection.commit()
    fid = cur.lastrowid
    cur.close()
    log_activity('farmer', fid, 'Registered account')
    return jsonify({'message': 'Registration successful! Pending government verification.'}), 201


@app.route('/api/login', methods=['POST'])
def login():
    data = request.get_json()
    cur = mysql.connection.cursor()
    cur.execute("SELECT * FROM farmers WHERE aadhaar_number=%s", (data.get('aadhaar_number'),))
    farmer = cur.fetchone()
    cur.close()
    if not farmer or not check_password_hash(farmer['password_hash'], data.get('password', '')):
        return jsonify({'error': 'Invalid Aadhaar or password'}), 401

    session['user_type']     = 'farmer'
    session['user_id']       = farmer['farmer_id']
    session['user_name']     = farmer['full_name']
    session['user_status']   = farmer['status']
    session['user_district'] = farmer['district']
    session['user_state']    = farmer['state']
    log_activity('farmer', farmer['farmer_id'], 'Logged in')
    return jsonify({'message': 'Login successful',
                    'farmer': {'id': farmer['farmer_id'], 'name': farmer['full_name'],
                               'status': farmer['status']}})


@app.route('/api/admin/login', methods=['POST'])
def admin_login():
    data = request.get_json()
    cur = mysql.connection.cursor()
    cur.execute("SELECT * FROM admins WHERE email=%s", (data.get('email'),))
    admin = cur.fetchone()
    cur.close()
    if not admin or not check_password_hash(admin['password_hash'], data.get('password', '')):
        return jsonify({'error': 'Invalid credentials'}), 401

    session['user_type'] = 'admin'
    session['user_id']   = admin['admin_id']
    session['user_name'] = admin['name']
    session['admin_role']= admin['role']
    log_activity('admin', admin['admin_id'], 'Admin logged in')
    return jsonify({'message': 'Admin login successful',
                    'admin': {'id': admin['admin_id'], 'name': admin['name'], 'role': admin['role']}})


@app.route('/api/logout', methods=['POST'])
def logout():
    log_activity(session.get('user_type'), session.get('user_id'), 'Logged out')
    session.clear()
    return jsonify({'message': 'Logged out'})


@app.route('/api/session')
def get_session():
    if 'user_type' in session:
        return jsonify({'logged_in': True, 'user_type': session['user_type'],
                        'user_id': session['user_id'], 'user_name': session['user_name'],
                        'status': session.get('user_status'),
                        'district': session.get('user_district'),
                        'state': session.get('user_state')})
    return jsonify({'logged_in': False})


# ══════════════════════════════════════════════════════
# FARMER APIs
# ══════════════════════════════════════════════════════
@app.route('/api/farmer/profile')
@farmer_required
def farmer_profile():
    cur = mysql.connection.cursor()
    cur.execute("SELECT * FROM farmers WHERE farmer_id=%s", (session['user_id'],))
    f = cur.fetchone()
    cur.close()
    if f:
        f.pop('password_hash', None)
        a = f['aadhaar_number']
        f['aadhaar_masked'] = 'XXXX-XXXX-' + a[-4:]
    return jsonify(f)


@app.route('/api/farmer/profile', methods=['PUT'])
@farmer_required
def update_farmer_profile():
    data = request.get_json()
    cur = mysql.connection.cursor()
    cur.execute("""UPDATE farmers SET full_name=%s, phone=%s, email=%s,
                   address=%s, pincode=%s, income=%s, category=%s, land_holding_type=%s
                   WHERE farmer_id=%s""",
                (data.get('full_name'), data.get('phone'), data.get('email'),
                 data.get('address'), data.get('pincode'), data.get('income') or None,
                 data.get('category'), data.get('land_holding_type'), session['user_id']))
    mysql.connection.commit()
    cur.close()
    log_activity('farmer', session['user_id'], 'Updated profile')
    return jsonify({'message': 'Profile updated'})


@app.route('/api/farmer/dashboard')
@farmer_required
def farmer_dashboard_data():
    fid = session['user_id']
    cur = mysql.connection.cursor()

    cur.execute("SELECT * FROM farmers WHERE farmer_id=%s", (fid,))
    farmer = cur.fetchone()
    farmer.pop('password_hash', None)

    cur.execute("SELECT * FROM farmer_land_summary WHERE farmer_id=%s", (fid,))
    land_row = cur.fetchone()
    total_land = float(land_row['total_land']) if land_row else 0.0

    cur.execute("SELECT * FROM crops WHERE farmer_id=%s", (fid,))
    crops = cur.fetchall()

    # Get eligible schemes
    cur.execute("SELECT * FROM schemes WHERE end_date >= CURDATE() OR end_date IS NULL")
    all_schemes = cur.fetchall()
    cur.execute("SELECT * FROM scheme_rules")
    all_rules = cur.fetchall()

    eligible_schemes = []
    for scheme in all_schemes:
        rules = [r for r in all_rules if r['scheme_id'] == scheme['scheme_id']]
        is_eligible, reasons = evaluate_eligibility(farmer, total_land, rules)
        if is_eligible:
            scheme['eligible'] = True
            scheme['eligibility_reasons'] = reasons
            eligible_schemes.append(scheme)

    cur.execute("""SELECT sa.*, s.scheme_name FROM scheme_applications sa
                   JOIN schemes s ON sa.scheme_id=s.scheme_id
                   WHERE sa.farmer_id=%s""", (fid,))
    applications = cur.fetchall()
    cur.close()

    return jsonify({
        'total_land': total_land,
        'active_crops': len(crops),
        'crops': crops,
        'eligible_schemes': eligible_schemes,
        'all_eligible_count': len(eligible_schemes),
        'applications': applications
    })


# ── Scheme Eligibility Check (standalone) ──────────
@app.route('/api/farmer/check-eligibility')
@farmer_required
def check_eligibility():
    fid = session['user_id']
    cur = mysql.connection.cursor()

    cur.execute("SELECT * FROM farmers WHERE farmer_id=%s", (fid,))
    farmer = cur.fetchone()
    farmer.pop('password_hash', None)

    cur.execute("SELECT * FROM farmer_land_summary WHERE farmer_id=%s", (fid,))
    land_row = cur.fetchone()
    total_land = float(land_row['total_land']) if land_row else 0.0

    cur.execute("SELECT * FROM schemes")
    schemes = cur.fetchall()

    cur.execute("SELECT * FROM scheme_rules")
    all_rules = cur.fetchall()

    cur.execute("SELECT scheme_id FROM scheme_applications WHERE farmer_id=%s", (fid,))
    applied = {r['scheme_id'] for r in cur.fetchall()}
    cur.close()

    result = []
    for s in schemes:
        rules = [r for r in all_rules if r['scheme_id'] == s['scheme_id']]
        eligible, reasons = evaluate_eligibility(farmer, total_land, rules)
        result.append({
            'scheme_id':   s['scheme_id'],
            'scheme_name': s['scheme_name'],
            'description': s['description'],
            'benefit':     s['benefit'],
            'end_date':    str(s['end_date']) if s['end_date'] else None,
            'eligible':    eligible,
            'already_applied': s['scheme_id'] in applied,
            'reasons':     reasons,
            'rules_count': len(rules)
        })

    result.sort(key=lambda x: (not x['eligible'], x['scheme_name']))
    return jsonify(result)


# ── Land Records ────────────────────────────────────
@app.route('/api/farmer/lands')
@farmer_required
def get_lands():
    cur = mysql.connection.cursor()
    cur.execute("SELECT * FROM land_records WHERE farmer_id=%s ORDER BY created_at DESC",
                (session['user_id'],))
    lands = cur.fetchall()
    cur.close()
    return jsonify(lands)


@app.route('/api/farmer/lands', methods=['POST'])
@farmer_required
def add_land():
    if session.get('user_status') != 'verified':
        return jsonify({'error': 'Account must be verified to add land records'}), 403
    data = request.get_json()
    cur = mysql.connection.cursor()
    cur.execute("""INSERT INTO land_records
                   (farmer_id, land_area, land_unit, soil_type, irrigation_type, location)
                   VALUES (%s,%s,%s,%s,%s,%s)""",
                (session['user_id'], data['land_area'], data.get('land_unit','acre'),
                 data.get('soil_type'), data.get('irrigation_type'), data.get('location')))
    mysql.connection.commit()
    cur.close()
    log_activity('farmer', session['user_id'], f"Added land: {data['land_area']} {data.get('land_unit','acre')}")
    return jsonify({'message': 'Land record added'}), 201


@app.route('/api/farmer/lands/<int:lid>', methods=['DELETE'])
@farmer_required
def delete_land(lid):
    cur = mysql.connection.cursor()
    cur.execute("DELETE FROM land_records WHERE land_id=%s AND farmer_id=%s",
                (lid, session['user_id']))
    mysql.connection.commit()
    cur.close()
    return jsonify({'message': 'Deleted'})


# ── Crops ───────────────────────────────────────────
@app.route('/api/farmer/crops')
@farmer_required
def get_crops():
    cur = mysql.connection.cursor()
    cur.execute("""SELECT c.*, l.location AS land_location, l.land_area, l.land_unit
                   FROM crops c LEFT JOIN land_records l ON c.land_id=l.land_id
                   WHERE c.farmer_id=%s ORDER BY c.created_at DESC""", (session['user_id'],))
    crops = cur.fetchall()
    cur.close()
    return jsonify(crops)


@app.route('/api/farmer/crops', methods=['POST'])
@farmer_required
def add_crop():
    if session.get('user_status') != 'verified':
        return jsonify({'error': 'Account must be verified to add crops'}), 403
    data = request.get_json()
    cur = mysql.connection.cursor()
    cur.execute("""INSERT INTO crops
                   (farmer_id, land_id, crop_name, season, sowing_date, harvesting_date,
                    yield_quantity, yield_unit)
                   VALUES (%s,%s,%s,%s,%s,%s,%s,%s)""",
                (session['user_id'], data.get('land_id') or None, data['crop_name'],
                 data.get('season'), data.get('sowing_date') or None,
                 data.get('harvesting_date') or None,
                 data.get('yield_quantity') or None, data.get('yield_unit','quintal')))
    mysql.connection.commit()
    cur.close()
    log_activity('farmer', session['user_id'], f"Added crop: {data['crop_name']}")
    return jsonify({'message': 'Crop added'}), 201


@app.route('/api/farmer/crops/<int:cid>', methods=['DELETE'])
@farmer_required
def delete_crop(cid):
    cur = mysql.connection.cursor()
    cur.execute("DELETE FROM crops WHERE crop_id=%s AND farmer_id=%s", (cid, session['user_id']))
    mysql.connection.commit()
    cur.close()
    return jsonify({'message': 'Deleted'})


# ── Scheme Apply ────────────────────────────────────
@app.route('/api/farmer/apply-scheme', methods=['POST'])
@farmer_required
def apply_scheme():
    if session.get('user_status') != 'verified':
        return jsonify({'error': 'Account must be verified'}), 403
    data = request.get_json()
    scheme_id = data.get('scheme_id')
    fid = session['user_id']

    # Re-check eligibility before applying
    cur = mysql.connection.cursor()
    cur.execute("SELECT * FROM farmers WHERE farmer_id=%s", (fid,))
    farmer = cur.fetchone()
    farmer.pop('password_hash', None)
    cur.execute("SELECT * FROM farmer_land_summary WHERE farmer_id=%s", (fid,))
    land_row = cur.fetchone()
    total_land = float(land_row['total_land']) if land_row else 0.0
    cur.execute("SELECT * FROM scheme_rules WHERE scheme_id=%s", (scheme_id,))
    rules = cur.fetchall()

    eligible, reasons = evaluate_eligibility(farmer, total_land, rules)
    if not eligible:
        cur.close()
        return jsonify({'error': 'You are not eligible for this scheme', 'reasons': reasons}), 403

    cur.execute("SELECT * FROM scheme_applications WHERE farmer_id=%s AND scheme_id=%s", (fid, scheme_id))
    if cur.fetchone():
        cur.close()
        return jsonify({'error': 'Already applied'}), 400

    cur.execute("INSERT INTO scheme_applications (farmer_id, scheme_id) VALUES (%s,%s)", (fid, scheme_id))
    mysql.connection.commit()
    cur.close()
    log_activity('farmer', fid, f'Applied for scheme ID {scheme_id}')
    return jsonify({'message': 'Application submitted successfully!'}), 201


@app.route('/api/schemes')
def get_schemes():
    cur = mysql.connection.cursor()
    cur.execute("SELECT * FROM schemes ORDER BY created_at DESC")
    schemes = cur.fetchall()
    cur.close()
    return jsonify(schemes)


# ══════════════════════════════════════════════════════
# ADMIN APIs
# ══════════════════════════════════════════════════════
@app.route('/api/admin/farmers')
@admin_required
def admin_get_farmers():
    status = request.args.get('status')
    district = request.args.get('district')
    cur = mysql.connection.cursor()
    q = """SELECT farmer_id, full_name, aadhaar_number, phone, state, district,
                  address, status, category, land_holding_type, income, created_at
           FROM farmers WHERE 1=1"""
    params = []
    if status:
        q += " AND status=%s"; params.append(status)
    if district:
        q += " AND district=%s"; params.append(district)
    q += " ORDER BY created_at DESC"
    cur.execute(q, params)
    farmers = cur.fetchall()
    cur.close()
    for f in farmers:
        a = f['aadhaar_number']
        f['aadhaar_masked'] = 'XXXX-XXXX-' + a[-4:]
    return jsonify(farmers)


@app.route('/api/admin/farmers/<int:fid>')
@admin_required
def admin_farmer_detail(fid):
    cur = mysql.connection.cursor()
    cur.execute("SELECT * FROM farmers WHERE farmer_id=%s", (fid,))
    farmer = cur.fetchone()
    if not farmer:
        return jsonify({'error': 'Not found'}), 404
    farmer.pop('password_hash', None)
    farmer['aadhaar_masked'] = 'XXXX-XXXX-' + farmer['aadhaar_number'][-4:]

    cur.execute("SELECT * FROM land_records WHERE farmer_id=%s", (fid,))
    lands = cur.fetchall()

    cur.execute("SELECT * FROM crops WHERE farmer_id=%s", (fid,))
    crops = cur.fetchall()

    cur.execute("""SELECT sa.*, s.scheme_name FROM scheme_applications sa
                   JOIN schemes s ON sa.scheme_id=s.scheme_id WHERE sa.farmer_id=%s""", (fid,))
    applications = cur.fetchall()
    cur.close()
    return jsonify({'farmer': farmer, 'lands': lands, 'crops': crops, 'applications': applications})


@app.route('/api/admin/verify/<int:fid>', methods=['PUT'])
@admin_required
def verify_farmer(fid):
    cur = mysql.connection.cursor()
    cur.execute("UPDATE farmers SET status='verified' WHERE farmer_id=%s", (fid,))
    mysql.connection.commit()
    cur.close()
    log_activity('admin', session['user_id'], f'Verified farmer {fid}')
    return jsonify({'message': 'Farmer verified'})


@app.route('/api/admin/reject/<int:fid>', methods=['PUT'])
@admin_required
def reject_farmer(fid):
    cur = mysql.connection.cursor()
    cur.execute("UPDATE farmers SET status='rejected' WHERE farmer_id=%s", (fid,))
    mysql.connection.commit()
    cur.close()
    log_activity('admin', session['user_id'], f'Rejected farmer {fid}')
    return jsonify({'message': 'Farmer rejected'})


@app.route('/api/admin/stats')
@admin_required
def admin_stats():
    cur = mysql.connection.cursor()
    cur.execute("SELECT COUNT(*) AS total FROM farmers")
    total = cur.fetchone()['total']
    cur.execute("SELECT COUNT(*) AS c FROM farmers WHERE status='verified'")
    verified = cur.fetchone()['c']
    cur.execute("SELECT COUNT(*) AS c FROM farmers WHERE status='pending'")
    pending = cur.fetchone()['c']
    cur.execute("SELECT COUNT(*) AS c FROM farmers WHERE status='rejected'")
    rejected = cur.fetchone()['c']
    cur.execute("SELECT district, COUNT(*) AS count FROM farmers GROUP BY district ORDER BY count DESC LIMIT 10")
    by_district = cur.fetchall()
    cur.execute("SELECT COUNT(*) AS c FROM land_records")
    lands = cur.fetchone()['c']
    cur.execute("SELECT COUNT(*) AS c FROM crops")
    crops = cur.fetchone()['c']
    cur.execute("SELECT COUNT(*) AS c FROM scheme_applications")
    apps = cur.fetchone()['c']
    cur.close()
    return jsonify({'total': total, 'verified': verified, 'pending': pending, 'rejected': rejected,
                    'by_district': by_district, 'land_records': lands,
                    'crop_records': crops, 'applications': apps})


@app.route('/api/admin/schemes', methods=['POST'])
@admin_required
def add_scheme_admin():
    data = request.get_json()
    cur = mysql.connection.cursor()
    cur.execute("""INSERT INTO schemes (scheme_name, description, benefit, start_date, end_date)
                   VALUES (%s,%s,%s,%s,%s)""",
                (data['scheme_name'], data.get('description'), data.get('benefit'),
                 data.get('start_date') or None, data.get('end_date') or None))
    mysql.connection.commit()
    scheme_id = cur.lastrowid

    # Add eligibility rules
    for rule in data.get('rules', []):
        cur.execute("""INSERT INTO scheme_rules (scheme_id, field_name, operator, value, logical_group)
                       VALUES (%s,%s,%s,%s,%s)""",
                    (scheme_id, rule['field_name'], rule['operator'],
                     rule['value'], rule.get('logical_group', 1)))
    mysql.connection.commit()
    cur.close()
    return jsonify({'message': 'Scheme added', 'scheme_id': scheme_id}), 201


@app.route('/api/admin/applications')
@admin_required
def admin_applications():
    cur = mysql.connection.cursor()
    cur.execute("""SELECT sa.*, f.full_name, f.district, s.scheme_name
                   FROM scheme_applications sa
                   JOIN farmers f ON sa.farmer_id=f.farmer_id
                   JOIN schemes s ON sa.scheme_id=s.scheme_id
                   ORDER BY sa.applied_at DESC""")
    apps = cur.fetchall()
    cur.close()
    return jsonify(apps)


@app.route('/api/admin/applications/<int:aid>', methods=['PUT'])
@admin_required
def update_application(aid):
    data = request.get_json()
    cur = mysql.connection.cursor()
    cur.execute("""UPDATE scheme_applications SET status=%s, reviewed_by=%s, reviewed_at=NOW()
                   WHERE application_id=%s""",
                (data['status'], session['user_id'], aid))
    mysql.connection.commit()
    cur.close()
    return jsonify({'message': f"Application {data['status']}"})


@app.route('/api/admin/logs')
@admin_required
def get_logs():
    cur = mysql.connection.cursor()
    cur.execute("SELECT * FROM activity_logs ORDER BY timestamp DESC LIMIT 100")
    logs = cur.fetchall()
    cur.close()
    return jsonify(logs)


@app.route('/api/admin/scheme-rules/<int:sid>')
@admin_required
def get_scheme_rules(sid):
    cur = mysql.connection.cursor()
    cur.execute("SELECT * FROM scheme_rules WHERE scheme_id=%s", (sid,))
    rules = cur.fetchall()
    cur.close()
    return jsonify(rules)


if __name__ == '__main__':
    app.run(debug=True, port=5000)

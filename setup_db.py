"""
AgriSync — Database Setup & Seed Script
Run once: python setup_db.py
"""
import mysql.connector
from werkzeug.security import generate_password_hash
from datetime import date, timedelta

DB_CONFIG = {
    'host':     'localhost',
    'user':     'root',
    'password': 'root',   # ← Change this
}

TABLES = [
    """CREATE TABLE IF NOT EXISTS farmers (
        farmer_id INT AUTO_INCREMENT PRIMARY KEY,
        full_name VARCHAR(100) NOT NULL,
        aadhaar_number VARCHAR(20) UNIQUE NOT NULL,
        phone VARCHAR(15),
        email VARCHAR(100),
        password_hash VARCHAR(255) NOT NULL,
        address TEXT,
        district VARCHAR(100),
        state VARCHAR(100),
        pincode VARCHAR(10),
        income DECIMAL(10,2),
        category ENUM('general','obc','sc','st') DEFAULT 'general',
        land_holding_type ENUM('marginal','small','medium','large') DEFAULT 'small',
        status ENUM('pending','verified','rejected') DEFAULT 'pending',
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )""",

    """CREATE TABLE IF NOT EXISTS admins (
        admin_id INT AUTO_INCREMENT PRIMARY KEY,
        name VARCHAR(100),
        email VARCHAR(100) UNIQUE,
        password_hash VARCHAR(255),
        role ENUM('district_admin','state_admin','super_admin') DEFAULT 'district_admin',
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )""",

    """CREATE TABLE IF NOT EXISTS land_records (
        land_id INT AUTO_INCREMENT PRIMARY KEY,
        farmer_id INT,
        land_area DECIMAL(10,2),
        land_unit ENUM('acre','hectare') DEFAULT 'acre',
        soil_type VARCHAR(50),
        irrigation_type VARCHAR(50),
        location VARCHAR(255),
        ownership_doc VARCHAR(255),
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (farmer_id) REFERENCES farmers(farmer_id) ON DELETE CASCADE
    )""",

    """CREATE TABLE IF NOT EXISTS crops (
        crop_id INT AUTO_INCREMENT PRIMARY KEY,
        farmer_id INT,
        land_id INT,
        crop_name VARCHAR(100),
        season ENUM('Kharif','Rabi','Zaid'),
        sowing_date DATE,
        harvesting_date DATE,
        yield_quantity DECIMAL(10,2),
        yield_unit VARCHAR(20),
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (farmer_id) REFERENCES farmers(farmer_id),
        FOREIGN KEY (land_id) REFERENCES land_records(land_id)
    )""",

    """CREATE TABLE IF NOT EXISTS schemes (
        scheme_id INT AUTO_INCREMENT PRIMARY KEY,
        scheme_name VARCHAR(150),
        description TEXT,
        benefit TEXT,
        start_date DATE,
        end_date DATE,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )""",

    """CREATE TABLE IF NOT EXISTS scheme_rules (
        rule_id INT AUTO_INCREMENT PRIMARY KEY,
        scheme_id INT,
        field_name VARCHAR(50),
        operator ENUM('=','>','<','>=','<=','IN'),
        value VARCHAR(100),
        logical_group INT DEFAULT 1,
        FOREIGN KEY (scheme_id) REFERENCES schemes(scheme_id) ON DELETE CASCADE
    )""",

    """CREATE TABLE IF NOT EXISTS scheme_applications (
        application_id INT AUTO_INCREMENT PRIMARY KEY,
        farmer_id INT,
        scheme_id INT,
        status ENUM('applied','approved','rejected') DEFAULT 'applied',
        applied_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        reviewed_by INT NULL,
        reviewed_at TIMESTAMP NULL,
        FOREIGN KEY (farmer_id) REFERENCES farmers(farmer_id),
        FOREIGN KEY (scheme_id) REFERENCES schemes(scheme_id),
        FOREIGN KEY (reviewed_by) REFERENCES admins(admin_id)
    )""",

    """CREATE TABLE IF NOT EXISTS sessions (
        session_id INT AUTO_INCREMENT PRIMARY KEY,
        user_type ENUM('farmer','admin'),
        user_id INT,
        token VARCHAR(255),
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        expires_at TIMESTAMP NULL
    )""",

    """CREATE TABLE IF NOT EXISTS activity_logs (
        log_id INT AUTO_INCREMENT PRIMARY KEY,
        user_type ENUM('farmer','admin'),
        user_id INT,
        action TEXT,
        timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )""",
]

VIEW_SQL = """
CREATE OR REPLACE VIEW farmer_land_summary AS
SELECT farmer_id, SUM(land_area) AS total_land
FROM land_records GROUP BY farmer_id
"""

def seed(conn):
    c = conn.cursor()

    # Admins
    admins = [
        ('Rajesh Kumar Singh',  'admin.indore@agrisync.gov.in',  generate_password_hash('Admin@123'), 'district_admin'),
        ('Priya Sharma',        'admin.bhopal@agrisync.gov.in',  generate_password_hash('Admin@123'), 'district_admin'),
        ('Amit Patel',          'admin.pune@agrisync.gov.in',    generate_password_hash('Admin@123'), 'district_admin'),
        ('Sunita Devi',         'state.mp@agrisync.gov.in',      generate_password_hash('Admin@123'), 'state_admin'),
        ('Dr. Vikas Mehta',     'super@agrisync.gov.in',         generate_password_hash('Super@123'), 'super_admin'),
    ]
    c.executemany("INSERT IGNORE INTO admins (name,email,password_hash,role) VALUES(%s,%s,%s,%s)", admins)

    # Farmers
    farmers = [
        ('Ram Prasad Yadav',    '123456789012', '9876543210', 'ram@mail.com',
         generate_password_hash('farmer123'), 'Village Barkheda', 'Indore', 'Madhya Pradesh',
         '452001', 80000, 'obc', 'small', 'verified'),
        ('Sunita Bai',          '234567890123', '9765432109', '',
         generate_password_hash('farmer123'), 'Village Devguradia', 'Indore', 'Madhya Pradesh',
         '452002', 40000, 'sc', 'marginal', 'verified'),
        ('Mohan Lal Patidar',   '345678901234', '9654321098', '',
         generate_password_hash('farmer123'), 'Village Simrol', 'Bhopal', 'Madhya Pradesh',
         '462001', 130000, 'general', 'medium', 'pending'),
        ('Geeta Devi Kushwah',  '456789012345', '9543210987', '',
         generate_password_hash('farmer123'), 'Gram Sanwer', 'Indore', 'Madhya Pradesh',
         '453551', 32000, 'st', 'marginal', 'pending'),
        ('Shivram Gurjar',      '567890123456', '9432109876', '',
         generate_password_hash('farmer123'), 'Village Hatod', 'Indore', 'Madhya Pradesh',
         '453111', 95000, 'obc', 'small', 'rejected'),
        ('Lalita Ahirwar',      '678901234567', '9321098765', '',
         generate_password_hash('farmer123'), 'Gram Mhow', 'Indore', 'Madhya Pradesh',
         '453441', 28000, 'sc', 'marginal', 'verified'),
    ]
    c.executemany("""INSERT IGNORE INTO farmers
        (full_name,aadhaar_number,phone,email,password_hash,address,district,state,
         pincode,income,category,land_holding_type,status)
        VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""", farmers)

    conn.commit()

    # Get farmer IDs for seeding lands/crops
    c.execute("SELECT farmer_id, full_name, status FROM farmers ORDER BY farmer_id")
    farmer_rows = c.fetchall()
    verified = [f[0] for f in farmer_rows if f[2] == 'verified']

    # Land records for verified farmers
    if len(verified) >= 1:
        c.execute("""INSERT IGNORE INTO land_records (farmer_id,land_area,land_unit,soil_type,irrigation_type,location)
                     VALUES (%s,2.5,'acre','Black Cotton','Borewell','Barkheda, Indore')""", (verified[0],))
        c.execute("""INSERT IGNORE INTO land_records (farmer_id,land_area,land_unit,soil_type,irrigation_type,location)
                     VALUES (%s,1.2,'acre','Alluvial','Canal','Barkheda, Indore')""", (verified[0],))
    if len(verified) >= 2:
        c.execute("""INSERT IGNORE INTO land_records (farmer_id,land_area,land_unit,soil_type,irrigation_type,location)
                     VALUES (%s,0.8,'acre','Red Laterite','Rainfed','Devguradia, Indore')""", (verified[1],))
    if len(verified) >= 3:
        c.execute("""INSERT IGNORE INTO land_records (farmer_id,land_area,land_unit,soil_type,irrigation_type,location)
                     VALUES (%s,0.5,'acre','Alluvial','Rainfed','Mhow, Indore')""", (verified[2],))
    conn.commit()

    # Crops
    c.execute("SELECT land_id, farmer_id FROM land_records ORDER BY land_id")
    land_rows = c.fetchall()
    if land_rows:
        lid0, fid0 = land_rows[0]
        c.execute("""INSERT IGNORE INTO crops (farmer_id,land_id,crop_name,season,sowing_date,harvesting_date,yield_quantity,yield_unit)
                     VALUES (%s,%s,'Wheat','Rabi','2024-11-15','2025-03-20',18.5,'quintal')""", (fid0, lid0))
        c.execute("""INSERT IGNORE INTO crops (farmer_id,land_id,crop_name,season,sowing_date,harvesting_date,yield_quantity,yield_unit)
                     VALUES (%s,%s,'Soybean','Kharif','2024-06-20','2024-10-15',12.0,'quintal')""", (fid0, lid0))
    if len(land_rows) >= 3:
        lid2, fid2 = land_rows[2]
        c.execute("""INSERT IGNORE INTO crops (farmer_id,land_id,crop_name,season,sowing_date,harvesting_date,yield_quantity,yield_unit)
                     VALUES (%s,%s,'Rice','Kharif','2024-07-01','2024-11-01',8.5,'quintal')""", (fid2, lid2))
    conn.commit()

    # Schemes with eligibility rules
    today = date.today()
    schemes_data = [
        {
            'name': 'PM-KISAN',
            'desc': 'Pradhan Mantri Kisan Samman Nidhi provides Rs 6000/year income support to small and marginal farmer families.',
            'benefit': 'Rs 6,000 per year in 3 installments of Rs 2,000 each directly to bank account.',
            'start': date(2019, 2, 24), 'end': today + timedelta(days=365),
            'rules': [
                {'field': 'land_holding_type', 'op': 'IN', 'val': 'marginal,small', 'grp': 1},
                {'field': 'income', 'op': '<=', 'val': '200000', 'grp': 1},
            ]
        },
        {
            'name': 'Pradhan Mantri Fasal Bima Yojana (PMFBY)',
            'desc': 'Crop insurance scheme providing comprehensive risk coverage for crops against natural calamities, pests and diseases.',
            'benefit': 'Insurance coverage at subsidized premium (2% for Kharif, 1.5% for Rabi crops).',
            'start': today - timedelta(days=180), 'end': today + timedelta(days=180),
            'rules': []  # open to all verified farmers
        },
        {
            'name': 'Soil Health Card Scheme',
            'desc': 'Free soil testing to help farmers use appropriate quantities of nutrients for improved productivity.',
            'benefit': 'Free Soil Health Card + fertilizer recommendations to optimize productivity.',
            'start': today - timedelta(days=365), 'end': today + timedelta(days=365),
            'rules': []  # open to all
        },
        {
            'name': 'PM Krishi Sinchai Yojana',
            'desc': 'Ensures access to protective irrigation to all agricultural farms (Har Khet Ko Pani) and more crop per drop.',
            'benefit': 'Subsidy up to 55% for small/marginal farmers on micro-irrigation systems.',
            'start': today - timedelta(days=180), 'end': today + timedelta(days=365),
            'rules': [
                {'field': 'land_holding_type', 'op': 'IN', 'val': 'marginal,small,medium', 'grp': 1},
            ]
        },
        {
            'name': 'Kisan Credit Card (KCC)',
            'desc': 'Provides farmers timely access to credit for agricultural needs, post-harvest expenses, and allied activities.',
            'benefit': 'Revolving credit up to Rs 3 lakh at 7% interest per annum (effectively 4% with 3% govt subvention).',
            'start': today - timedelta(days=730), 'end': today + timedelta(days=365),
            'rules': [
                {'field': 'income', 'op': '<=', 'val': '300000', 'grp': 1},
            ]
        },
        {
            'name': 'National Agriculture Market (e-NAM)',
            'desc': 'Online trading platform for agricultural commodities enabling farmers to get better price discovery.',
            'benefit': 'Direct market access, transparent price discovery, online payment — no middlemen.',
            'start': today - timedelta(days=500), 'end': today + timedelta(days=500),
            'rules': []  # open to all
        },
        {
            'name': 'SC/ST Farmer Special Subsidy',
            'desc': 'Special subsidy scheme for Scheduled Caste and Scheduled Tribe farmers for agricultural equipment and inputs.',
            'benefit': 'Up to 75% subsidy on agricultural equipment, seeds, and fertilizers.',
            'start': today - timedelta(days=90), 'end': today + timedelta(days=270),
            'rules': [
                {'field': 'category', 'op': 'IN', 'val': 'sc,st', 'grp': 1},
            ]
        },
        {
            'name': 'Marginal Farmer Income Support',
            'desc': 'Extra income support for marginal farmers with very low land holdings.',
            'benefit': 'Rs 4,000 additional support per year for marginal farmers.',
            'start': today - timedelta(days=60), 'end': today + timedelta(days=300),
            'rules': [
                {'field': 'land_holding_type', 'op': '=', 'val': 'marginal', 'grp': 1},
                {'field': 'income', 'op': '<=', 'val': '60000', 'grp': 1},
            ]
        },
    ]

    for s in schemes_data:
        c.execute("""INSERT IGNORE INTO schemes (scheme_name, description, benefit, start_date, end_date)
                     SELECT %s,%s,%s,%s,%s WHERE NOT EXISTS
                     (SELECT 1 FROM schemes WHERE scheme_name=%s)""",
                  (s['name'], s['desc'], s['benefit'], s['start'], s['end'], s['name']))
        conn.commit()
        c.execute("SELECT scheme_id FROM schemes WHERE scheme_name=%s", (s['name'],))
        row = c.fetchone()
        if not row:
            continue
        sid = row[0]
        for r in s['rules']:
            c.execute("""INSERT IGNORE INTO scheme_rules (scheme_id,field_name,operator,value,logical_group)
                         SELECT %s,%s,%s,%s,%s WHERE NOT EXISTS
                         (SELECT 1 FROM scheme_rules WHERE scheme_id=%s AND field_name=%s AND logical_group=%s)""",
                      (sid, r['field'], r['op'], r['val'], r['grp'], sid, r['field'], r['grp']))
    conn.commit()
    c.close()


def main():
    print("🌾 AgriSync — Database Setup")
    print("=" * 40)
    try:
        conn = mysql.connector.connect(**DB_CONFIG)
        c = conn.cursor()
        c.execute("CREATE DATABASE IF NOT EXISTS agrisync CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci")
        c.execute("USE agrisync")
        conn.commit()

        for sql in TABLES:
            try:
                c.execute(sql)
                conn.commit()
            except Exception as e:
                print(f"  Table warn: {e}")

        c.execute(VIEW_SQL)
        conn.commit()
        c.close()
        print("✅ Tables created!")

        seed(conn)
        conn.close()

        print("\n✅ Database seeded!")
        print("\n📋 DEMO ADMIN ACCOUNTS:")
        print("  admin.indore@agrisync.gov.in  | Admin@123  (District: Indore)")
        print("  admin.bhopal@agrisync.gov.in  | Admin@123  (District: Bhopal)")
        print("  super@agrisync.gov.in         | Super@123  (Super Admin)")
        print("\n👨‍🌾 DEMO FARMER ACCOUNTS (Aadhaar | Password):")
        print("  123456789012 | farmer123  → Verified")
        print("  234567890123 | farmer123  → Verified")
        print("  345678901234 | farmer123  → Pending")
        print("  456789012345 | farmer123  → Pending")
        print("\n🚀 Run the app:  python app.py")
        print("   Then open:   http://localhost:5000")

    except Exception as e:
        print(f"❌ Error: {e}")
        print("   Make sure MySQL is running and DB_CONFIG credentials are correct.")


if __name__ == '__main__':
    main()

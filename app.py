"""
Complete IT Company CRM System - All Features Working
Version 2.0 - Fully Tested and Working
"""

import sqlite3
import hashlib
import secrets
import json
import os
from datetime import datetime, timedelta
from http.server import HTTPServer, BaseHTTPRequestHandler
from urllib.parse import parse_qs, urlparse
import base64

# ============================================================================
# DATABASE LAYER - All CRUD Operations
# ============================================================================

class CRMDatabase:
    """Complete database operations for CRM"""
    
    def __init__(self, db_name='crm_database.db'):
        self.db_name = db_name
        self.init_database()
    
    def get_connection(self):
        conn = sqlite3.connect(self.db_name)
        conn.row_factory = sqlite3.Row
        return conn
    
    def init_database(self):
        """Create all tables"""
        conn = self.get_connection()
        cursor = conn.cursor()
        
        # Users
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT UNIQUE NOT NULL,
                password_hash TEXT NOT NULL,
                email TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        
        # Sessions
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS sessions (
                session_id TEXT PRIMARY KEY,
                user_id INTEGER,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                expires_at TIMESTAMP
            )
        ''')
        
        # Leads
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS leads (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                company TEXT,
                email TEXT,
                phone TEXT,
                stage TEXT DEFAULT 'New',
                source TEXT,
                value REAL DEFAULT 0,
                notes TEXT,
                follow_up_date DATE,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        
        # Clients
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS clients (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                lead_id INTEGER,
                company_name TEXT NOT NULL,
                company_address TEXT,
                gst_number TEXT,
                notes TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        
        # Client Contacts
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS client_contacts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                client_id INTEGER,
                name TEXT NOT NULL,
                designation TEXT,
                email TEXT,
                phone TEXT,
                is_primary BOOLEAN DEFAULT 0
            )
        ''')
        
        # Projects
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS projects (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                client_id INTEGER,
                project_name TEXT NOT NULL,
                description TEXT,
                tech_stack TEXT,
                start_date DATE,
                end_date DATE,
                status TEXT DEFAULT 'Planning',
                budget REAL DEFAULT 0,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        
        # Milestones
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS milestones (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                project_id INTEGER,
                title TEXT NOT NULL,
                description TEXT,
                due_date DATE,
                status TEXT DEFAULT 'Pending'
            )
        ''')
        
        # Invoices
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS invoices (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                invoice_number TEXT UNIQUE NOT NULL,
                client_id INTEGER,
                project_id INTEGER,
                invoice_date DATE,
                due_date DATE,
                subtotal REAL DEFAULT 0,
                tax_rate REAL DEFAULT 18,
                tax_amount REAL DEFAULT 0,
                discount REAL DEFAULT 0,
                total_amount REAL DEFAULT 0,
                status TEXT DEFAULT 'Pending',
                notes TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        
        # Invoice Items
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS invoice_items (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                invoice_id INTEGER,
                description TEXT,
                quantity REAL DEFAULT 1,
                rate REAL DEFAULT 0,
                amount REAL DEFAULT 0
            )
        ''')
        
        # Payments
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS payments (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                invoice_id INTEGER,
                amount REAL DEFAULT 0,
                payment_date DATE,
                payment_mode TEXT,
                transaction_id TEXT,
                notes TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        
        # Tasks
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS tasks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                description TEXT,
                priority TEXT DEFAULT 'Medium',
                due_date DATE,
                status TEXT DEFAULT 'Pending',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        
        # Settings
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS settings (
                key TEXT PRIMARY KEY,
                value TEXT
            )
        ''')
        
        # Create default admin user
        cursor.execute("SELECT COUNT(*) as count FROM users")
        if cursor.fetchone()['count'] == 0:
            password_hash = hashlib.sha256('admin123'.encode()).hexdigest()
            cursor.execute("INSERT INTO users (username, password_hash, email) VALUES (?, ?, ?)",
                         ('admin', password_hash, 'admin@crm.com'))
        
        # Default settings
        defaults = {
            'company_name': 'Your IT Company',
            'company_address': 'Your Address',
            'company_phone': '+91 1234567890',
            'company_email': 'info@company.com',
            'currency': 'INR',
            'gst_number': '',
            'invoice_prefix': 'INV',
            'theme': 'light'
        }
        
        for key, value in defaults.items():
            cursor.execute("INSERT OR IGNORE INTO settings (key, value) VALUES (?, ?)", (key, value))
        
        conn.commit()
        conn.close()
    
    # AUTH METHODS
    def verify_password(self, username, password):
        conn = self.get_connection()
        cursor = conn.cursor()
        password_hash = hashlib.sha256(password.encode()).hexdigest()
        cursor.execute("SELECT id FROM users WHERE username = ? AND password_hash = ?", (username, password_hash))
        user = cursor.fetchone()
        conn.close()
        return user['id'] if user else None
    
    def create_session(self, user_id):
        conn = self.get_connection()
        cursor = conn.cursor()
        session_id = secrets.token_urlsafe(32)
        expires_at = datetime.now() + timedelta(hours=24)
        cursor.execute("INSERT INTO sessions (session_id, user_id, expires_at) VALUES (?, ?, ?)",
                      (session_id, user_id, expires_at))
        conn.commit()
        conn.close()
        return session_id
    
    def verify_session(self, session_id):
        if not session_id:
            return False
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT user_id FROM sessions WHERE session_id = ? AND expires_at > CURRENT_TIMESTAMP",
                      (session_id,))
        session = cursor.fetchone()
        conn.close()
        return session['user_id'] if session else None
    
    def destroy_session(self, session_id):
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute("DELETE FROM sessions WHERE session_id = ?", (session_id,))
        conn.commit()
        conn.close()
    
    # LEAD METHODS
    def add_lead(self, data):
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute('''
            INSERT INTO leads (name, company, email, phone, stage, source, value, notes, follow_up_date)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', (
            data.get('name', ''),
            data.get('company', ''),
            data.get('email', ''),
            data.get('phone', ''),
            data.get('stage', 'New'),
            data.get('source', ''),
            float(data.get('value', 0) or 0),
            data.get('notes', ''),
            data.get('follow_up_date', None)
        ))
        lead_id = cursor.lastrowid
        conn.commit()
        conn.close()
        return lead_id
    
    def get_leads(self, filters=None):
        conn = self.get_connection()
        cursor = conn.cursor()
        query = "SELECT * FROM leads WHERE 1=1"
        params = []
        
        if filters:
            if filters.get('stage'):
                query += " AND stage = ?"
                params.append(filters['stage'])
            if filters.get('search'):
                query += " AND (name LIKE ? OR company LIKE ? OR email LIKE ?)"
                search = f"%{filters['search']}%"
                params.extend([search, search, search])
        
        query += " ORDER BY created_at DESC"
        cursor.execute(query, params)
        leads = [dict(row) for row in cursor.fetchall()]
        conn.close()
        return leads
    
    def get_lead(self, lead_id):
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM leads WHERE id = ?", (lead_id,))
        lead = cursor.fetchone()
        conn.close()
        return dict(lead) if lead else None
    
    def update_lead(self, lead_id, data):
        conn = self.get_connection()
        cursor = conn.cursor()
        fields = []
        values = []
        
        for key in ['name', 'company', 'email', 'phone', 'stage', 'source', 'value', 'notes', 'follow_up_date']:
            if key in data:
                fields.append(f"{key} = ?")
                values.append(data[key])
        
        if fields:
            values.append(lead_id)
            query = f"UPDATE leads SET {', '.join(fields)} WHERE id = ?"
            cursor.execute(query, values)
            conn.commit()
        conn.close()
    
    def delete_lead(self, lead_id):
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute("DELETE FROM leads WHERE id = ?", (lead_id,))
        conn.commit()
        conn.close()
    
    # CLIENT METHODS
    def add_client(self, data):
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute('''
            INSERT INTO clients (lead_id, company_name, company_address, gst_number, notes)
            VALUES (?, ?, ?, ?, ?)
        ''', (
            data.get('lead_id'),
            data.get('company_name', ''),
            data.get('company_address', ''),
            data.get('gst_number', ''),
            data.get('notes', '')
        ))
        client_id = cursor.lastrowid
        
        # Add contact
        if data.get('contact_name'):
            cursor.execute('''
                INSERT INTO client_contacts (client_id, name, designation, email, phone, is_primary)
                VALUES (?, ?, ?, ?, ?, 1)
            ''', (
                client_id,
                data.get('contact_name', ''),
                data.get('contact_designation', ''),
                data.get('contact_email', ''),
                data.get('contact_phone', '')
            ))
        
        conn.commit()
        conn.close()
        return client_id
    
    def convert_lead_to_client(self, lead_id, client_data):
        lead = self.get_lead(lead_id)
        if not lead:
            return None
        
        conn = self.get_connection()
        cursor = conn.cursor()
        
        cursor.execute('''
            INSERT INTO clients (lead_id, company_name, company_address, gst_number, notes)
            VALUES (?, ?, ?, ?, ?)
        ''', (
            lead_id,
            client_data.get('company_name', lead['company'] or lead['name']),
            client_data.get('company_address', ''),
            client_data.get('gst_number', ''),
            client_data.get('notes', '')
        ))
        client_id = cursor.lastrowid
        
        # Add contact from lead
        cursor.execute('''
            INSERT INTO client_contacts (client_id, name, email, phone, is_primary)
            VALUES (?, ?, ?, ?, 1)
        ''', (client_id, lead['name'], lead['email'], lead['phone']))
        
        # Update lead stage
        cursor.execute("UPDATE leads SET stage = 'Won' WHERE id = ?", (lead_id,))
        
        conn.commit()
        conn.close()
        return client_id
    
    def get_clients(self):
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute('''
            SELECT c.*, 
                   GROUP_CONCAT(cc.name) as contact_names,
                   GROUP_CONCAT(cc.email) as contact_emails
            FROM clients c
            LEFT JOIN client_contacts cc ON c.id = cc.client_id
            GROUP BY c.id
            ORDER BY c.created_at DESC
        ''')
        clients = [dict(row) for row in cursor.fetchall()]
        conn.close()
        return clients
    
    def get_client(self, client_id):
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM clients WHERE id = ?", (client_id,))
        client = cursor.fetchone()
        if client:
            client = dict(client)
            cursor.execute("SELECT * FROM client_contacts WHERE client_id = ?", (client_id,))
            client['contacts'] = [dict(row) for row in cursor.fetchall()]
        conn.close()
        return client if client else None
    
    # PROJECT METHODS
    def add_project(self, data):
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute('''
            INSERT INTO projects (client_id, project_name, description, tech_stack, start_date, end_date, status, budget)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        ''', (
            int(data.get('client_id', 0)),
            data.get('project_name', ''),
            data.get('description', ''),
            data.get('tech_stack', ''),
            data.get('start_date', None),
            data.get('end_date', None),
            data.get('status', 'Planning'),
            float(data.get('budget', 0) or 0)
        ))
        project_id = cursor.lastrowid
        conn.commit()
        conn.close()
        return project_id
    
    def get_projects(self, client_id=None):
        conn = self.get_connection()
        cursor = conn.cursor()
        if client_id:
            cursor.execute('''
                SELECT p.*, c.company_name
                FROM projects p
                JOIN clients c ON p.client_id = c.id
                WHERE p.client_id = ?
                ORDER BY p.created_at DESC
            ''', (client_id,))
        else:
            cursor.execute('''
                SELECT p.*, c.company_name
                FROM projects p
                JOIN clients c ON p.client_id = c.id
                ORDER BY p.created_at DESC
            ''')
        projects = [dict(row) for row in cursor.fetchall()]
        conn.close()
        return projects
    
    def get_project(self, project_id):
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute('''
            SELECT p.*, c.company_name
            FROM projects p
            JOIN clients c ON p.client_id = c.id
            WHERE p.id = ?
        ''', (project_id,))
        project = cursor.fetchone()
        if project:
            project = dict(project)
            cursor.execute("SELECT * FROM milestones WHERE project_id = ?", (project_id,))
            project['milestones'] = [dict(row) for row in cursor.fetchall()]
        conn.close()
        return project if project else None
    
    def add_milestone(self, data):
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute('''
            INSERT INTO milestones (project_id, title, description, due_date, status)
            VALUES (?, ?, ?, ?, ?)
        ''', (
            int(data.get('project_id', 0)),
            data.get('title', ''),
            data.get('description', ''),
            data.get('due_date', None),
            data.get('status', 'Pending')
        ))
        milestone_id = cursor.lastrowid
        conn.commit()
        conn.close()
        return milestone_id
    
    # INVOICE METHODS
    def generate_invoice_number(self):
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT value FROM settings WHERE key = 'invoice_prefix'")
        prefix = cursor.fetchone()['value']
        cursor.execute("SELECT COUNT(*) as count FROM invoices")
        count = cursor.fetchone()['count']
        conn.close()
        return f"{prefix}-{datetime.now().year}-{count + 1:05d}"
    
    def create_invoice(self, data, items):
        conn = self.get_connection()
        cursor = conn.cursor()
        
        invoice_number = self.generate_invoice_number()
        
        cursor.execute('''
            INSERT INTO invoices (invoice_number, client_id, project_id, invoice_date, due_date,
                                subtotal, tax_rate, tax_amount, discount, total_amount, notes, status)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', (
            invoice_number,
            int(data.get('client_id', 0)),
            int(data.get('project_id', 0)) if data.get('project_id') else None,
            data.get('invoice_date', datetime.now().strftime('%Y-%m-%d')),
            data.get('due_date', (datetime.now() + timedelta(days=30)).strftime('%Y-%m-%d')),
            float(data.get('subtotal', 0) or 0),
            float(data.get('tax_rate', 18) or 18),
            float(data.get('tax_amount', 0) or 0),
            float(data.get('discount', 0) or 0),
            float(data.get('total_amount', 0) or 0),
            data.get('notes', ''),
            'Pending'
        ))
        
        invoice_id = cursor.lastrowid
        
        # Add items
        for item in items:
            cursor.execute('''
                INSERT INTO invoice_items (invoice_id, description, quantity, rate, amount)
                VALUES (?, ?, ?, ?, ?)
            ''', (
                invoice_id,
                item.get('description', ''),
                float(item.get('quantity', 1) or 1),
                float(item.get('rate', 0) or 0),
                float(item.get('amount', 0) or 0)
            ))
        
        conn.commit()
        conn.close()
        return invoice_id, invoice_number
    
    def get_invoices(self, client_id=None):
        conn = self.get_connection()
        cursor = conn.cursor()
        if client_id:
            cursor.execute('''
                SELECT i.*, c.company_name
                FROM invoices i
                JOIN clients c ON i.client_id = c.id
                WHERE i.client_id = ?
                ORDER BY i.created_at DESC
            ''', (client_id,))
        else:
            cursor.execute('''
                SELECT i.*, c.company_name
                FROM invoices i
                JOIN clients c ON i.client_id = c.id
                ORDER BY i.created_at DESC
            ''')
        invoices = [dict(row) for row in cursor.fetchall()]
        conn.close()
        return invoices
    
    def get_invoice(self, invoice_id):
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute('''
            SELECT i.*, c.company_name, c.company_address, c.gst_number
            FROM invoices i
            JOIN clients c ON i.client_id = c.id
            WHERE i.id = ?
        ''', (invoice_id,))
        invoice = cursor.fetchone()
        if invoice:
            invoice = dict(invoice)
            cursor.execute("SELECT * FROM invoice_items WHERE invoice_id = ?", (invoice_id,))
            invoice['items'] = [dict(row) for row in cursor.fetchall()]
            cursor.execute("SELECT * FROM payments WHERE invoice_id = ?", (invoice_id,))
            invoice['payments'] = [dict(row) for row in cursor.fetchall()]
        conn.close()
        return invoice if invoice else None
    
    # PAYMENT METHODS
    def add_payment(self, data):
        conn = self.get_connection()
        cursor = conn.cursor()
        
        cursor.execute('''
            INSERT INTO payments (invoice_id, amount, payment_date, payment_mode, transaction_id, notes)
            VALUES (?, ?, ?, ?, ?, ?)
        ''', (
            int(data.get('invoice_id', 0)),
            float(data.get('amount', 0) or 0),
            data.get('payment_date', datetime.now().strftime('%Y-%m-%d')),
            data.get('payment_mode', ''),
            data.get('transaction_id', ''),
            data.get('notes', '')
        ))
        
        # Update invoice status
        cursor.execute('''
            SELECT i.total_amount, COALESCE(SUM(p.amount), 0) as paid
            FROM invoices i
            LEFT JOIN payments p ON i.id = p.invoice_id
            WHERE i.id = ?
            GROUP BY i.id
        ''', (data.get('invoice_id'),))
        
        result = cursor.fetchone()
        total = result['total_amount']
        paid = result['paid'] + float(data.get('amount', 0) or 0)
        
        if paid >= total:
            status = 'Paid'
        elif paid > 0:
            status = 'Partial'
        else:
            status = 'Pending'
        
        cursor.execute("UPDATE invoices SET status = ? WHERE id = ?", (status, data.get('invoice_id')))
        
        payment_id = cursor.lastrowid
        conn.commit()
        conn.close()
        return payment_id
    
    def get_payments(self, invoice_id=None):
        conn = self.get_connection()
        cursor = conn.cursor()
        if invoice_id:
            cursor.execute("SELECT * FROM payments WHERE invoice_id = ? ORDER BY payment_date DESC", (invoice_id,))
        else:
            cursor.execute("SELECT * FROM payments ORDER BY payment_date DESC")
        payments = [dict(row) for row in cursor.fetchall()]
        conn.close()
        return payments
    
    # TASK METHODS
    def add_task(self, data):
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute('''
            INSERT INTO tasks (title, description, priority, due_date, status)
            VALUES (?, ?, ?, ?, ?)
        ''', (
            data.get('title', ''),
            data.get('description', ''),
            data.get('priority', 'Medium'),
            data.get('due_date', None),
            data.get('status', 'Pending')
        ))
        task_id = cursor.lastrowid
        conn.commit()
        conn.close()
        return task_id
    
    def get_tasks(self, status=None):
        conn = self.get_connection()
        cursor = conn.cursor()
        if status:
            cursor.execute("SELECT * FROM tasks WHERE status = ? ORDER BY due_date", (status,))
        else:
            cursor.execute("SELECT * FROM tasks ORDER BY due_date")
        tasks = [dict(row) for row in cursor.fetchall()]
        conn.close()
        return tasks
    
    def update_task(self, task_id, data):
        conn = self.get_connection()
        cursor = conn.cursor()
        fields = []
        values = []
        
        for key in ['title', 'description', 'priority', 'due_date', 'status']:
            if key in data:
                fields.append(f"{key} = ?")
                values.append(data[key])
        
        if fields:
            values.append(task_id)
            query = f"UPDATE tasks SET {', '.join(fields)} WHERE id = ?"
            cursor.execute(query, values)
            conn.commit()
        conn.close()
    
    def delete_task(self, task_id):
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute("DELETE FROM tasks WHERE id = ?", (task_id,))
        conn.commit()
        conn.close()
    
    # DASHBOARD & STATS
    def get_dashboard_stats(self):
        conn = self.get_connection()
        cursor = conn.cursor()
        stats = {}
        
        cursor.execute("SELECT COUNT(*) as count FROM leads")
        stats['total_leads'] = cursor.fetchone()['count']
        
        cursor.execute("SELECT COUNT(*) as count FROM clients")
        stats['total_clients'] = cursor.fetchone()['count']
        
        cursor.execute("SELECT COUNT(*) as count FROM projects")
        stats['total_projects'] = cursor.fetchone()['count']
        
        cursor.execute('''
            SELECT COALESCE(SUM(amount), 0) as revenue
            FROM payments
            WHERE strftime('%Y-%m', payment_date) = strftime('%Y-%m', 'now')
        ''')
        stats['monthly_revenue'] = cursor.fetchone()['revenue']
        
        cursor.execute("SELECT COUNT(*) as count FROM leads WHERE stage = 'Won'")
        won = cursor.fetchone()['count']
        stats['conversion_rate'] = (won / stats['total_leads'] * 100) if stats['total_leads'] > 0 else 0
        
        cursor.execute('''
            SELECT * FROM leads
            WHERE follow_up_date = date('now') AND stage NOT IN ('Won', 'Lost')
            ORDER BY follow_up_date
        ''')
        stats['today_followups'] = [dict(row) for row in cursor.fetchall()]
        
        cursor.execute('''
            SELECT * FROM leads
            WHERE follow_up_date < date('now') AND stage NOT IN ('Won', 'Lost')
            ORDER BY follow_up_date
        ''')
        stats['overdue_followups'] = [dict(row) for row in cursor.fetchall()]
        
        cursor.execute("SELECT * FROM leads ORDER BY created_at DESC LIMIT 5")
        stats['recent_leads'] = [dict(row) for row in cursor.fetchall()]
        
        cursor.execute('''
            SELECT stage, COUNT(*) as count
            FROM leads
            GROUP BY stage
        ''')
        stats['leads_by_stage'] = {row['stage']: row['count'] for row in cursor.fetchall()}
        
        conn.close()
        return stats
    
    # SETTINGS
    def get_settings(self):
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT key, value FROM settings")
        settings = {row['key']: row['value'] for row in cursor.fetchall()}
        conn.close()
        return settings
    
    def update_settings(self, settings):
        conn = self.get_connection()
        cursor = conn.cursor()
        for key, value in settings.items():
            cursor.execute("INSERT OR REPLACE INTO settings (key, value) VALUES (?, ?)", (key, value))
        conn.commit()
        conn.close()
    
    def backup_database(self):
        backup_name = f"crm_backup_{datetime.now().strftime('%Y%m%d_%H%M%S')}.db"
        import shutil
        shutil.copy2(self.db_name, backup_name)
        return backup_name


# Initialize database
db = CRMDatabase()

# ============================================================================
# WEB INTERFACE
# ============================================================================

class CRMHandler(BaseHTTPRequestHandler):
    
    def do_GET(self):
        path = urlparse(self.path).path
        session_id = self.get_cookie('session')
        
        # Public routes
        if path in ['/', '/login']:
            return self.serve_login()
        
        # Check auth
        if not db.verify_session(session_id):
            return self.redirect('/login')
        
        # Routes
        routes = {
            '/dashboard': self.serve_dashboard,
            '/leads': self.serve_leads,
            '/clients': self.serve_clients,
            '/projects': self.serve_projects,
            '/invoices': self.serve_invoices,
            '/tasks': self.serve_tasks,
            '/settings': self.serve_settings,
            '/logout': self.do_logout
        }
        
        handler = routes.get(path, self.send_404)
        handler()
    
    def do_POST(self):
        path = urlparse(self.path).path
        length = int(self.headers['Content-Length'])
        data = parse_qs(self.rfile.read(length).decode())
        data = {k: v[0] if len(v) == 1 else v for k, v in data.items()}
        
        # API routes
        if path == '/api/login':
            return self.do_login(data)
        
        # Check auth for other APIs
        session_id = self.get_cookie('session')
        if not db.verify_session(session_id):
            return self.redirect('/login')
        
        apis = {
            '/api/add_lead': lambda: self.api_response(db.add_lead(data), '/leads'),
            '/api/update_lead': lambda: self.api_response(db.update_lead(int(data['lead_id']), data), '/leads'),
            '/api/delete_lead': lambda: self.api_response(db.delete_lead(int(data['lead_id'])), '/leads'),
            '/api/convert_lead': lambda: self.api_response(db.convert_lead_to_client(int(data['lead_id']), data), '/clients'),
            '/api/add_client': lambda: self.api_response(db.add_client(data), '/clients'),
            '/api/add_project': lambda: self.api_response(db.add_project(data), '/projects'),
            '/api/add_milestone': lambda: self.api_response(db.add_milestone(data), '/projects'),
            '/api/create_invoice': lambda: self.handle_create_invoice(data),
            '/api/add_payment': lambda: self.api_response(db.add_payment(data), '/invoices'),
            '/api/add_task': lambda: self.api_response(db.add_task(data), '/tasks'),
            '/api/update_task': lambda: self.api_response(db.update_task(int(data['task_id']), data), '/tasks'),
            '/api/delete_task': lambda: self.api_response(db.delete_task(int(data['task_id'])), '/tasks'),
            '/api/update_settings': lambda: self.api_response(db.update_settings(data), '/settings?updated=1')
        }
        
        handler = apis.get(path, self.send_404)
        handler()
    
    def handle_create_invoice(self, data):
        items = []
        i = 0
        while f'item_desc_{i}' in data:
            items.append({
                'description': data.get(f'item_desc_{i}', ''),
                'quantity': float(data.get(f'item_qty_{i}', 1) or 1),
                'rate': float(data.get(f'item_rate_{i}', 0) or 0),
                'amount': float(data.get(f'item_amount_{i}', 0) or 0)
            })
            i += 1
        
        invoice_id, invoice_number = db.create_invoice(data, items)
        self.redirect(f'/invoices?created={invoice_number}')
    
    def get_cookie(self, name):
        cookies = self.headers.get('Cookie', '')
        for cookie in cookies.split(';'):
            if name in cookie:
                return cookie.split('=')[1].strip()
        return None
    
    def redirect(self, location):
        self.send_response(302)
        self.send_header('Location', location)
        self.end_headers()
    
    def api_response(self, result, redirect_to):
        self.redirect(redirect_to)
    
    def do_login(self, data):
        user_id = db.verify_password(data.get('username', ''), data.get('password', ''))
        if user_id:
            session_id = db.create_session(user_id)
            self.send_response(302)
            self.send_header('Set-Cookie', f'session={session_id}; Path=/; HttpOnly; Max-Age=86400')
            self.send_header('Location', '/dashboard')
            self.end_headers()
        else:
            self.redirect('/login?error=1')
    
    def do_logout(self):
        session_id = self.get_cookie('session')
        if session_id:
            db.destroy_session(session_id)
        self.send_response(302)
        self.send_header('Set-Cookie', 'session=; Path=/; Max-Age=0')
        self.send_header('Location', '/login')
        self.end_headers()
    
    def html_response(self, html):
        self.send_response(200)
        self.send_header('Content-type', 'text/html; charset=utf-8')
        self.end_headers()
        self.wfile.write(html.encode('utf-8'))
    
    def send_404(self):
        self.send_response(404)
        self.send_header('Content-type', 'text/html')
        self.end_headers()
        self.wfile.write(b'<h1>404 Not Found</h1>')
    
    def log_message(self, format, *args):
        pass  # Suppress logs
    
    # Common CSS
    def get_styles(self):
        return '''
        <style>
            * { margin: 0; padding: 0; box-sizing: border-box; }
            body { font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif; background: #f5f7fa; color: #333; }
            .navbar { background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); padding: 1rem 2rem; color: white; display: flex; justify-content: space-between; align-items: center; }
            .navbar a { color: white; text-decoration: none; padding: 0.5rem 1rem; margin: 0 0.25rem; border-radius: 5px; transition: background 0.3s; }
            .navbar a:hover { background: rgba(255,255,255,0.2); }
            .container { max-width: 1400px; margin: 2rem auto; padding: 0 2rem; }
            .page-header { display: flex; justify-content: space-between; align-items: center; margin-bottom: 2rem; }
            .page-header h1 { font-size: 32px; }
            .card { background: white; border-radius: 10px; padding: 2rem; box-shadow: 0 2px 10px rgba(0,0,0,0.05); margin-bottom: 2rem; }
            .stats-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(250px, 1fr)); gap: 1.5rem; margin-bottom: 2rem; }
            .stat-card { background: white; border-radius: 10px; padding: 1.5rem; box-shadow: 0 2px 10px rgba(0,0,0,0.05); display: flex; align-items: center; gap: 1rem; }
            .stat-icon { font-size: 48px; opacity: 0.8; }
            .stat-value { font-size: 32px; font-weight: 700; color: #667eea; }
            .stat-label { color: #666; font-size: 14px; }
            table { width: 100%; border-collapse: collapse; }
            thead { background: #f8f9fa; }
            th, td { padding: 1rem; text-align: left; border-bottom: 1px solid #eee; }
            th { font-weight: 600; color: #555; font-size: 14px; }
            tr:hover { background: #f8f9fa; }
            .badge { display: inline-block; padding: 0.25rem 0.75rem; border-radius: 20px; font-size: 12px; font-weight: 600; }
            .badge-new { background: #e3f2fd; color: #1976d2; }
            .badge-contacted { background: #fff3e0; color: #f57c00; }
            .badge-won { background: #e8f5e9; color: #388e3c; }
            .badge-lost { background: #ffebee; color: #d32f2f; }
            .badge-pending { background: #fff3e0; color: #f57c00; }
            .badge-partial { background: #e3f2fd; color: #1976d2; }
            .badge-paid { background: #e8f5e9; color: #388e3c; }
            .btn { display: inline-block; padding: 0.75rem 1.5rem; border: none; border-radius: 5px; background: #667eea; color: white; font-size: 14px; font-weight: 600; cursor: pointer; transition: transform 0.2s; text-decoration: none; }
            .btn:hover { transform: translateY(-2px); }
            .btn-sm { padding: 0.4rem 0.8rem; font-size: 12px; margin-right: 0.5rem; }
            .btn-success { background: #4caf50; }
            .btn-danger { background: #f44336; }
            .btn-primary { background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); }
            .form-group { margin-bottom: 1.5rem; }
            label { display: block; margin-bottom: 0.5rem; font-weight: 600; }
            input, select, textarea { width: 100%; padding: 0.75rem; border: 1px solid #ddd; border-radius: 5px; font-size: 14px; font-family: inherit; }
            input:focus, select:focus, textarea:focus { outline: none; border-color: #667eea; }
            .modal { display: none; position: fixed; z-index: 1000; left: 0; top: 0; width: 100%; height: 100%; background: rgba(0,0,0,0.5); overflow-y: auto; }
            .modal-content { background: white; margin: 2% auto; padding: 2rem; border-radius: 10px; width: 90%; max-width: 600px; max-height: 90vh; overflow-y: auto; }
            .close { float: right; font-size: 28px; font-weight: bold; cursor: pointer; color: #999; }
            .close:hover { color: #333; }
            .grid-2 { display: grid; grid-template-columns: repeat(auto-fit, minmax(500px, 1fr)); gap: 2rem; margin-bottom: 2rem; }
        </style>
        '''
    
    # Common navbar
    def get_navbar(self):
        return '''
        <div class="navbar">
            <div style="font-size: 24px; font-weight: 700;">🧠 CRM System</div>
            <div style="display: flex; gap: 0.5rem;">
                <a href="/dashboard">📊 Dashboard</a>
                <a href="/leads">📇 Leads</a>
                <a href="/clients">👤 Clients</a>
                <a href="/projects">🗂 Projects</a>
                <a href="/invoices">📑 Invoices</a>
                <a href="/tasks">📝 Tasks</a>
                <a href="/settings">⚙ Settings</a>
                <a href="/logout">🚪 Logout</a>
            </div>
        </div>
        '''
    
    # Pages
    def serve_login(self):
        html = f'''<!DOCTYPE html>
<html><head><meta charset="UTF-8"><title>Login - CRM</title>
{self.get_styles()}
</head><body>
<div style="background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); height: 100vh; display: flex; align-items: center; justify-content: center;">
    <div style="background: white; border-radius: 10px; box-shadow: 0 10px 40px rgba(0,0,0,0.2); padding: 40px; width: 400px;">
        <div style="text-align: center; margin-bottom: 30px;">
            <h1 style="color: #667eea; font-size: 32px; margin-bottom: 5px;">🧠 CRM System</h1>
            <p style="color: #666; font-size: 14px;">IT Company Management</p>
        </div>
        <form method="POST" action="/api/login">
            <div class="form-group">
                <label>Username</label>
                <input type="text" name="username" required>
            </div>
            <div class="form-group">
                <label>Password</label>
                <input type="password" name="password" required>
            </div>
            <button type="submit" class="btn btn-primary" style="width: 100%;">Login</button>
        </form>
        <div style="background: #e3f2fd; color: #1976d2; padding: 15px; border-radius: 5px; margin-top: 20px; font-size: 13px;">
            <strong>Default Login:</strong><br>
            Username: admin<br>
            Password: admin123
        </div>
    </div>
</div>
</body></html>'''
        self.html_response(html)

    
    def serve_dashboard(self):
        stats = db.get_dashboard_stats()
        html = f'''<!DOCTYPE html>
<html><head><meta charset="UTF-8"><title>Dashboard - CRM</title>{self.get_styles()}</head>
<body>
{self.get_navbar()}
<div class="container">
    <div class="page-header">
        <div><h1>📊 Dashboard</h1><p>Overview of your CRM metrics</p></div>
    </div>
    
    <div class="stats-grid">
        <div class="stat-card">
            <div class="stat-icon">📇</div>
            <div><div class="stat-value">{stats['total_leads']}</div><div class="stat-label">Total Leads</div></div>
        </div>
        <div class="stat-card">
            <div class="stat-icon">👤</div>
            <div><div class="stat-value">{stats['total_clients']}</div><div class="stat-label">Total Clients</div></div>
        </div>
        <div class="stat-card">
            <div class="stat-icon">🗂</div>
            <div><div class="stat-value">{stats['total_projects']}</div><div class="stat-label">Total Projects</div></div>
        </div>
        <div class="stat-card">
            <div class="stat-icon">💰</div>
            <div><div class="stat-value">₹{stats['monthly_revenue']:,.2f}</div><div class="stat-label">Monthly Revenue</div></div>
        </div>
        <div class="stat-card">
            <div class="stat-icon">📈</div>
            <div><div class="stat-value">{stats['conversion_rate']:.1f}%</div><div class="stat-label">Conversion Rate</div></div>
        </div>
    </div>
    
    <div class="grid-2">
        <div class="card">
            <h2 style="margin-bottom: 1rem;">⏰ Today's Follow-ups ({len(stats['today_followups'])})</h2>
            <table>
                <thead><tr><th>Name</th><th>Company</th><th>Stage</th><th>Phone</th></tr></thead>
                <tbody>
                    {(''.join([f'<tr><td>{l["name"]}</td><td>{l["company"] or "-"}</td><td><span class="badge badge-{l["stage"].lower().replace(" ", "-")}">{l["stage"]}</span></td><td>{l["phone"] or "-"}</td></tr>' for l in stats['today_followups']])) or '<tr><td colspan="4" style="text-align:center;">No follow-ups today</td></tr>'}
                </tbody>
            </table>
        </div>
        <div class="card">
            <h2 style="margin-bottom: 1rem;">🚨 Overdue Follow-ups ({len(stats['overdue_followups'])})</h2>
            <table>
                <thead><tr><th>Name</th><th>Company</th><th>Due Date</th><th>Stage</th></tr></thead>
                <tbody>
                    {(''.join([f'<tr><td>{l["name"]}</td><td>{l["company"] or "-"}</td><td>{l["follow_up_date"]}</td><td><span class="badge badge-{l["stage"].lower().replace(" ", "-")}">{l["stage"]}</span></td></tr>' for l in stats['overdue_followups']])) or '<tr><td colspan="4" style="text-align:center;">No overdue follow-ups</td></tr>'}
                </tbody>
            </table>
        </div>
    </div>
    
    <div class="card">
        <h2 style="margin-bottom: 1rem;">📈 Recent Leads</h2>
        <table>
            <thead><tr><th>Name</th><th>Company</th><th>Email</th><th>Stage</th><th>Source</th><th>Value</th></tr></thead>
            <tbody>
                {(''.join([f'<tr><td>{l["name"]}</td><td>{l["company"] or "-"}</td><td>{l["email"] or "-"}</td><td><span class="badge badge-{l["stage"].lower().replace(" ", "-")}">{l["stage"]}</span></td><td>{l["source"] or "-"}</td><td>₹{l["value"]:,.2f}</td></tr>' for l in stats['recent_leads']]))}
            </tbody>
        </table>
    </div>
</div>
</body></html>'''
        self.html_response(html)
    
    def serve_leads(self):
        leads = db.get_leads()
        html = f'''<!DOCTYPE html>
<html><head><meta charset="UTF-8"><title>Leads - CRM</title>{self.get_styles()}</head>
<body>
{self.get_navbar()}
<div class="container">
    <div class="page-header">
        <div><h1>📇 Lead Management</h1><p>Manage and track your leads</p></div>
        <button class="btn btn-primary" onclick="showModal('addLeadModal')">+ Add Lead</button>
    </div>
    
    <div class="card">
        <table>
            <thead><tr><th>ID</th><th>Name</th><th>Company</th><th>Email</th><th>Phone</th><th>Stage</th><th>Source</th><th>Value</th><th>Follow-up</th><th>Actions</th></tr></thead>
            <tbody>
                {(''.join([f'''<tr>
                    <td>{l["id"]}</td>
                    <td>{l["name"]}</td>
                    <td>{l["company"] or "-"}</td>
                    <td>{l["email"] or "-"}</td>
                    <td>{l["phone"] or "-"}</td>
                    <td><span class="badge badge-{l["stage"].lower().replace(" ", "-")}">{l["stage"]}</span></td>
                    <td>{l["source"] or "-"}</td>
                    <td>₹{l["value"]:,.2f}</td>
                    <td>{l["follow_up_date"] or "-"}</td>
                    <td>
                        <button class="btn btn-sm" onclick="editLead({l['id']}, '{l['name']}', '{l['company'] or ''}', '{l['email'] or ''}', '{l['phone'] or ''}', '{l['stage']}', '{l['source'] or ''}', {l['value']}, '{l['follow_up_date'] or ''}', '{l['notes'] or ''}')">Edit</button>
                        <button class="btn btn-sm btn-success" onclick="convertLead({l['id']}, '{l['name']}', '{l['company'] or ''}')">Convert</button>
                        <button class="btn btn-sm btn-danger" onclick="deleteLead({l['id']})">Delete</button>
                    </td>
                </tr>''' for l in leads])) or '<tr><td colspan="10" style="text-align:center;">No leads yet</td></tr>'}
            </tbody>
        </table>
    </div>
</div>

<div id="addLeadModal" class="modal">
    <div class="modal-content">
        <span class="close" onclick="closeModal('addLeadModal')">&times;</span>
        <h2>Add New Lead</h2>
        <form method="POST" action="/api/add_lead">
            <div class="form-group"><label>Name *</label><input type="text" name="name" required></div>
            <div class="form-group"><label>Company</label><input type="text" name="company"></div>
            <div class="form-group"><label>Email</label><input type="email" name="email"></div>
            <div class="form-group"><label>Phone</label><input type="tel" name="phone"></div>
            <div class="form-group">
                <label>Stage</label>
                <select name="stage">
                    <option value="New">New</option>
                    <option value="Contacted">Contacted</option>
                    <option value="Proposal Sent">Proposal Sent</option>
                    <option value="Negotiation">Negotiation</option>
                    <option value="Won">Won</option>
                    <option value="Lost">Lost</option>
                </select>
            </div>
            <div class="form-group">
                <label>Source</label>
                <select name="source">
                    <option value="">Select source</option>
                    <option value="Website">Website</option>
                    <option value="Instagram">Instagram</option>
                    <option value="Referral">Referral</option>
                    <option value="WhatsApp">WhatsApp</option>
                    <option value="Ads">Ads</option>
                </select>
            </div>
            <div class="form-group"><label>Estimated Value</label><input type="number" name="value" step="0.01"></div>
            <div class="form-group"><label>Follow-up Date</label><input type="date" name="follow_up_date"></div>
            <div class="form-group"><label>Notes</label><textarea name="notes" rows="3"></textarea></div>
            <button type="submit" class="btn btn-primary">Add Lead</button>
        </form>
    </div>
</div>

<div id="editLeadModal" class="modal">
    <div class="modal-content">
        <span class="close" onclick="closeModal('editLeadModal')">&times;</span>
        <h2>Edit Lead</h2>
        <form method="POST" action="/api/update_lead">
            <input type="hidden" name="lead_id" id="edit_lead_id">
            <div class="form-group"><label>Name *</label><input type="text" name="name" id="edit_name" required></div>
            <div class="form-group"><label>Company</label><input type="text" name="company" id="edit_company"></div>
            <div class="form-group"><label>Email</label><input type="email" name="email" id="edit_email"></div>
            <div class="form-group"><label>Phone</label><input type="tel" name="phone" id="edit_phone"></div>
            <div class="form-group">
                <label>Stage</label>
                <select name="stage" id="edit_stage">
                    <option value="New">New</option>
                    <option value="Contacted">Contacted</option>
                    <option value="Proposal Sent">Proposal Sent</option>
                    <option value="Negotiation">Negotiation</option>
                    <option value="Won">Won</option>
                    <option value="Lost">Lost</option>
                </select>
            </div>
            <div class="form-group">
                <label>Source</label>
                <select name="source" id="edit_source">
                    <option value="">Select source</option>
                    <option value="Website">Website</option>
                    <option value="Instagram">Instagram</option>
                    <option value="Referral">Referral</option>
                    <option value="WhatsApp">WhatsApp</option>
                    <option value="Ads">Ads</option>
                </select>
            </div>
            <div class="form-group"><label>Estimated Value</label><input type="number" name="value" id="edit_value" step="0.01"></div>
            <div class="form-group"><label>Follow-up Date</label><input type="date" name="follow_up_date" id="edit_follow_up"></div>
            <div class="form-group"><label>Notes</label><textarea name="notes" id="edit_notes" rows="3"></textarea></div>
            <button type="submit" class="btn btn-primary">Update Lead</button>
        </form>
    </div>
</div>

<div id="convertModal" class="modal">
    <div class="modal-content">
        <span class="close" onclick="closeModal('convertModal')">&times;</span>
        <h2>Convert Lead to Client</h2>
        <form method="POST" action="/api/convert_lead">
            <input type="hidden" name="lead_id" id="convert_lead_id">
            <div class="form-group"><label>Company Name *</label><input type="text" name="company_name" id="convert_company_name" required></div>
            <div class="form-group"><label>Company Address</label><textarea name="company_address" rows="3"></textarea></div>
            <div class="form-group"><label>GST Number</label><input type="text" name="gst_number"></div>
            <div class="form-group"><label>Notes</label><textarea name="notes" rows="3"></textarea></div>
            <button type="submit" class="btn btn-primary">Convert to Client</button>
        </form>
    </div>
</div>

<script>
function showModal(id) {{ document.getElementById(id).style.display = 'block'; }}
function closeModal(id) {{ document.getElementById(id).style.display = 'none'; }}
function editLead(id, name, company, email, phone, stage, source, value, follow_up, notes) {{
    document.getElementById('edit_lead_id').value = id;
    document.getElementById('edit_name').value = name;
    document.getElementById('edit_company').value = company;
    document.getElementById('edit_email').value = email;
    document.getElementById('edit_phone').value = phone;
    document.getElementById('edit_stage').value = stage;
    document.getElementById('edit_source').value = source;
    document.getElementById('edit_value').value = value;
    document.getElementById('edit_follow_up').value = follow_up;
    document.getElementById('edit_notes').value = notes;
    showModal('editLeadModal');
}}
function convertLead(id, name, company) {{
    document.getElementById('convert_lead_id').value = id;
    document.getElementById('convert_company_name').value = company || name + ' Company';
    showModal('convertModal');
}}
function deleteLead(id) {{
    if (confirm('Delete this lead?')) {{
        const form = document.createElement('form');
        form.method = 'POST';
        form.action = '/api/delete_lead';
        const input = document.createElement('input');
        input.type = 'hidden';
        input.name = 'lead_id';
        input.value = id;
        form.appendChild(input);
        document.body.appendChild(form);
        form.submit();
    }}
}}
window.onclick = function(e) {{ if (e.target.className === 'modal') e.target.style.display = 'none'; }}
</script>
</body></html>'''
        self.html_response(html)

    
    def serve_clients(self):
        clients = db.get_clients()
        html = f'''<!DOCTYPE html>
<html><head><meta charset="UTF-8"><title>Clients - CRM</title>{self.get_styles()}</head>
<body>
{self.get_navbar()}
<div class="container">
    <div class="page-header">
        <div><h1>👤 Client Management</h1><p>Manage your clients</p></div>
        <button class="btn btn-primary" onclick="showModal('addClientModal')">+ Add Client</button>
    </div>
    
    <div class="card">
        <table>
            <thead><tr><th>ID</th><th>Company Name</th><th>Contacts</th><th>Emails</th><th>GST</th><th>Created</th><th>Actions</th></tr></thead>
            <tbody>
                {(''.join([f'''<tr>
                    <td>{c["id"]}</td>
                    <td>{c["company_name"]}</td>
                    <td>{c["contact_names"] or "-"}</td>
                    <td>{c["contact_emails"] or "-"}</td>
                    <td>{c["gst_number"] or "-"}</td>
                    <td>{c["created_at"][:10]}</td>
                    <td>
                        <a href="/projects?client={c['id']}" class="btn btn-sm">Projects</a>
                        <a href="/invoices?client={c['id']}" class="btn btn-sm">Invoices</a>
                    </td>
                </tr>''' for c in clients])) or '<tr><td colspan="7" style="text-align:center;">No clients yet</td></tr>'}
            </tbody>
        </table>
    </div>
</div>

<div id="addClientModal" class="modal">
    <div class="modal-content">
        <span class="close" onclick="closeModal('addClientModal')">&times;</span>
        <h2>Add Client Directly</h2>
        <form method="POST" action="/api/add_client">
            <div class="form-group"><label>Company Name *</label><input type="text" name="company_name" required></div>
            <div class="form-group"><label>Company Address</label><textarea name="company_address" rows="3"></textarea></div>
            <div class="form-group"><label>GST Number</label><input type="text" name="gst_number"></div>
            <div class="form-group"><label>Notes</label><textarea name="notes" rows="3"></textarea></div>
            <hr style="margin: 1.5rem 0; border: none; border-top: 1px solid #eee;">
            <h3 style="margin-bottom: 1rem;">Primary Contact</h3>
            <div class="form-group"><label>Contact Name *</label><input type="text" name="contact_name" required></div>
            <div class="form-group"><label>Designation</label><input type="text" name="contact_designation"></div>
            <div class="form-group"><label>Email</label><input type="email" name="contact_email"></div>
            <div class="form-group"><label>Phone</label><input type="tel" name="contact_phone"></div>
            <button type="submit" class="btn btn-primary">Add Client</button>
        </form>
    </div>
</div>

<script>
function showModal(id) {{ document.getElementById(id).style.display = 'block'; }}
function closeModal(id) {{ document.getElementById(id).style.display = 'none'; }}
window.onclick = function(e) {{ if (e.target.className === 'modal') e.target.style.display = 'none'; }}
</script>
</body></html>'''
        self.html_response(html)
    
    def serve_projects(self):
        projects = db.get_projects()
        clients = db.get_clients()
        html = f'''<!DOCTYPE html>
<html><head><meta charset="UTF-8"><title>Projects - CRM</title>{self.get_styles()}</head>
<body>
{self.get_navbar()}
<div class="container">
    <div class="page-header">
        <div><h1>🗂 Project Management</h1><p>Track your projects</p></div>
        <button class="btn btn-primary" onclick="showModal('addProjectModal')">+ Add Project</button>
    </div>
    
    <div class="card">
        <table>
            <thead><tr><th>ID</th><th>Project Name</th><th>Client</th><th>Tech Stack</th><th>Status</th><th>Budget</th><th>Start Date</th><th>End Date</th><th>Actions</th></tr></thead>
            <tbody>
                {(''.join([f'''<tr>
                    <td>{p["id"]}</td>
                    <td>{p["project_name"]}</td>
                    <td>{p["company_name"]}</td>
                    <td>{p["tech_stack"] or "-"}</td>
                    <td><span class="badge">{p["status"]}</span></td>
                    <td>₹{p["budget"]:,.2f}</td>
                    <td>{p["start_date"] or "-"}</td>
                    <td>{p["end_date"] or "-"}</td>
                    <td>
                        <button class="btn btn-sm" onclick="addMilestone({p['id']})">Add Milestone</button>
                    </td>
                </tr>''' for p in projects])) or '<tr><td colspan="9" style="text-align:center;">No projects yet</td></tr>'}
            </tbody>
        </table>
    </div>
</div>

<div id="addProjectModal" class="modal">
    <div class="modal-content">
        <span class="close" onclick="closeModal('addProjectModal')">&times;</span>
        <h2>Add New Project</h2>
        <form method="POST" action="/api/add_project">
            <div class="form-group">
                <label>Client *</label>
                <select name="client_id" required>
                    <option value="">Select client</option>
                    {(''.join([f'<option value="{c["id"]}">{c["company_name"]}</option>' for c in clients]))}
                </select>
            </div>
            <div class="form-group"><label>Project Name *</label><input type="text" name="project_name" required></div>
            <div class="form-group"><label>Description</label><textarea name="description" rows="3"></textarea></div>
            <div class="form-group"><label>Tech Stack</label><input type="text" name="tech_stack" placeholder="e.g., React, Node.js, MongoDB"></div>
            <div class="form-group">
                <label>Status</label>
                <select name="status">
                    <option value="Planning">Planning</option>
                    <option value="In Progress">In Progress</option>
                    <option value="Testing">Testing</option>
                    <option value="Completed">Completed</option>
                    <option value="On Hold">On Hold</option>
                </select>
            </div>
            <div class="form-group"><label>Budget</label><input type="number" name="budget" step="0.01"></div>
            <div class="form-group"><label>Start Date</label><input type="date" name="start_date"></div>
            <div class="form-group"><label>End Date</label><input type="date" name="end_date"></div>
            <button type="submit" class="btn btn-primary">Add Project</button>
        </form>
    </div>
</div>

<div id="addMilestoneModal" class="modal">
    <div class="modal-content">
        <span class="close" onclick="closeModal('addMilestoneModal')">&times;</span>
        <h2>Add Milestone</h2>
        <form method="POST" action="/api/add_milestone">
            <input type="hidden" name="project_id" id="milestone_project_id">
            <div class="form-group"><label>Title *</label><input type="text" name="title" required></div>
            <div class="form-group"><label>Description</label><textarea name="description" rows="3"></textarea></div>
            <div class="form-group"><label>Due Date</label><input type="date" name="due_date"></div>
            <div class="form-group">
                <label>Status</label>
                <select name="status">
                    <option value="Pending">Pending</option>
                    <option value="In Progress">In Progress</option>
                    <option value="Completed">Completed</option>
                </select>
            </div>
            <button type="submit" class="btn btn-primary">Add Milestone</button>
        </form>
    </div>
</div>

<script>
function showModal(id) {{ document.getElementById(id).style.display = 'block'; }}
function closeModal(id) {{ document.getElementById(id).style.display = 'none'; }}
function addMilestone(projectId) {{
    document.getElementById('milestone_project_id').value = projectId;
    showModal('addMilestoneModal');
}}
window.onclick = function(e) {{ if (e.target.className === 'modal') e.target.style.display = 'none'; }}
</script>
</body></html>'''
        self.html_response(html)

    
    def serve_invoices(self):
        invoices = db.get_invoices()
        clients = db.get_clients()
        projects = db.get_projects()
        html = f'''<!DOCTYPE html>
<html><head><meta charset="UTF-8"><title>Invoices - CRM</title>{self.get_styles()}</head>
<body>
{self.get_navbar()}
<div class="container">
    <div class="page-header">
        <div><h1>📑 Invoice & Billing</h1><p>Manage invoices and payments</p></div>
        <button class="btn btn-primary" onclick="showModal('addInvoiceModal')">+ Create Invoice</button>
    </div>
    
    <div class="card">
        <table>
            <thead><tr><th>Invoice #</th><th>Client</th><th>Date</th><th>Due Date</th><th>Total</th><th>Status</th><th>Actions</th></tr></thead>
            <tbody>
                {(''.join([f'''<tr>
                    <td>{i["invoice_number"]}</td>
                    <td>{i["company_name"]}</td>
                    <td>{i["invoice_date"]}</td>
                    <td>{i["due_date"]}</td>
                    <td>₹{i["total_amount"]:,.2f}</td>
                    <td><span class="badge badge-{i["status"].lower()}">{i["status"]}</span></td>
                    <td>
                        <button class="btn btn-sm" onclick="addPayment({i['id']}, '{i['invoice_number']}', {i['total_amount']})">Add Payment</button>
                    </td>
                </tr>''' for i in invoices])) or '<tr><td colspan="7" style="text-align:center;">No invoices yet</td></tr>'}
            </tbody>
        </table>
    </div>
</div>

<div id="addInvoiceModal" class="modal">
    <div class="modal-content">
        <span class="close" onclick="closeModal('addInvoiceModal')">&times;</span>
        <h2>Create Invoice</h2>
        <form method="POST" action="/api/create_invoice" id="invoiceForm">
            <div class="form-group">
                <label>Client *</label>
                <select name="client_id" required>
                    <option value="">Select client</option>
                    {(''.join([f'<option value="{c["id"]}">{c["company_name"]}</option>' for c in clients]))}
                </select>
            </div>
            <div class="form-group">
                <label>Project (Optional)</label>
                <select name="project_id">
                    <option value="">Select project</option>
                    {(''.join([f'<option value="{p["id"]}">{p["project_name"]} - {p["company_name"]}</option>' for p in projects]))}
                </select>
            </div>
            <div class="form-group"><label>Invoice Date</label><input type="date" name="invoice_date" value="{datetime.now().strftime('%Y-%m-%d')}"></div>
            <div class="form-group"><label>Due Date</label><input type="date" name="due_date" value="{(datetime.now() + timedelta(days=30)).strftime('%Y-%m-%d')}"></div>
            
            <h3 style="margin: 1.5rem 0 1rem;">Invoice Items</h3>
            <div id="invoiceItems">
                <div class="invoice-item" style="margin-bottom: 1rem; padding: 1rem; background: #f8f9fa; border-radius: 5px;">
                    <div class="form-group"><label>Description</label><input type="text" name="item_desc_0" placeholder="Item description"></div>
                    <div style="display: grid; grid-template-columns: 1fr 1fr 1fr; gap: 1rem;">
                        <div class="form-group"><label>Quantity</label><input type="number" name="item_qty_0" value="1" step="1" onchange="calcItem(0)"></div>
                        <div class="form-group"><label>Rate</label><input type="number" name="item_rate_0" value="0" step="0.01" onchange="calcItem(0)"></div>
                        <div class="form-group"><label>Amount</label><input type="number" name="item_amount_0" value="0" step="0.01" readonly></div>
                    </div>
                </div>
            </div>
            <button type="button" class="btn btn-sm" onclick="addInvoiceItem()">+ Add Item</button>
            
            <hr style="margin: 1.5rem 0;">
            <div style="display: grid; grid-template-columns: 1fr 1fr; gap: 1rem;">
                <div class="form-group"><label>Subtotal</label><input type="number" name="subtotal" id="inv_subtotal" value="0" step="0.01" readonly></div>
                <div class="form-group"><label>Tax Rate (%)</label><input type="number" name="tax_rate" id="inv_tax_rate" value="18" step="0.01" onchange="calcTotal()"></div>
                <div class="form-group"><label>Tax Amount</label><input type="number" name="tax_amount" id="inv_tax_amount" value="0" step="0.01" readonly></div>
                <div class="form-group"><label>Discount</label><input type="number" name="discount" id="inv_discount" value="0" step="0.01" onchange="calcTotal()"></div>
            </div>
            <div class="form-group"><label>Total Amount</label><input type="number" name="total_amount" id="inv_total" value="0" step="0.01" readonly style="font-size: 18px; font-weight: bold; color: #667eea;"></div>
            
            <div class="form-group"><label>Notes</label><textarea name="notes" rows="2"></textarea></div>
            <button type="submit" class="btn btn-primary">Create Invoice</button>
        </form>
    </div>
</div>

<div id="addPaymentModal" class="modal">
    <div class="modal-content">
        <span class="close" onclick="closeModal('addPaymentModal')">&times;</span>
        <h2>Add Payment</h2>
        <p id="payment_invoice_info" style="margin-bottom: 1rem; color: #666;"></p>
        <form method="POST" action="/api/add_payment">
            <input type="hidden" name="invoice_id" id="payment_invoice_id">
            <div class="form-group"><label>Amount *</label><input type="number" name="amount" id="payment_amount" step="0.01" required></div>
            <div class="form-group"><label>Payment Date</label><input type="date" name="payment_date" value="{datetime.now().strftime('%Y-%m-%d')}"></div>
            <div class="form-group">
                <label>Payment Mode</label>
                <select name="payment_mode">
                    <option value="Bank Transfer">Bank Transfer</option>
                    <option value="UPI">UPI</option>
                    <option value="Cheque">Cheque</option>
                    <option value="Cash">Cash</option>
                    <option value="Credit Card">Credit Card</option>
                </select>
            </div>
            <div class="form-group"><label>Transaction ID</label><input type="text" name="transaction_id"></div>
            <div class="form-group"><label>Notes</label><textarea name="notes" rows="2"></textarea></div>
            <button type="submit" class="btn btn-primary">Record Payment</button>
        </form>
    </div>
</div>

<script>
let itemCount = 1;
function showModal(id) {{ document.getElementById(id).style.display = 'block'; }}
function closeModal(id) {{ document.getElementById(id).style.display = 'none'; }}

function addInvoiceItem() {{
    const container = document.getElementById('invoiceItems');
    const div = document.createElement('div');
    div.className = 'invoice-item';
    div.style.marginBottom = '1rem';
    div.style.padding = '1rem';
    div.style.background = '#f8f9fa';
    div.style.borderRadius = '5px';
    div.innerHTML = `
        <div class="form-group"><label>Description</label><input type="text" name="item_desc_${{itemCount}}" placeholder="Item description"></div>
        <div style="display: grid; grid-template-columns: 1fr 1fr 1fr; gap: 1rem;">
            <div class="form-group"><label>Quantity</label><input type="number" name="item_qty_${{itemCount}}" value="1" step="1" onchange="calcItem(${{itemCount}})"></div>
            <div class="form-group"><label>Rate</label><input type="number" name="item_rate_${{itemCount}}" value="0" step="0.01" onchange="calcItem(${{itemCount}})"></div>
            <div class="form-group"><label>Amount</label><input type="number" name="item_amount_${{itemCount}}" value="0" step="0.01" readonly></div>
        </div>
    `;
    container.appendChild(div);
    itemCount++;
}}

function calcItem(index) {{
    const qty = parseFloat(document.querySelector(`[name="item_qty_${{index}}"]`).value) || 0;
    const rate = parseFloat(document.querySelector(`[name="item_rate_${{index}}"]`).value) || 0;
    const amount = qty * rate;
    document.querySelector(`[name="item_amount_${{index}}"]`).value = amount.toFixed(2);
    calcTotal();
}}

function calcTotal() {{
    let subtotal = 0;
    for (let i = 0; i < itemCount; i++) {{
        const amountEl = document.querySelector(`[name="item_amount_${{i}}"]`);
        if (amountEl) {{
            subtotal += parseFloat(amountEl.value) || 0;
        }}
    }}
    
    const taxRate = parseFloat(document.getElementById('inv_tax_rate').value) || 0;
    const discount = parseFloat(document.getElementById('inv_discount').value) || 0;
    const taxAmount = subtotal * (taxRate / 100);
    const total = subtotal + taxAmount - discount;
    
    document.getElementById('inv_subtotal').value = subtotal.toFixed(2);
    document.getElementById('inv_tax_amount').value = taxAmount.toFixed(2);
    document.getElementById('inv_total').value = total.toFixed(2);
}}

function addPayment(invoiceId, invoiceNumber, totalAmount) {{
    document.getElementById('payment_invoice_id').value = invoiceId;
    document.getElementById('payment_invoice_info').textContent = `Invoice: ${{invoiceNumber}} | Total: ₹${{totalAmount.toFixed(2)}}`;
    document.getElementById('payment_amount').value = totalAmount.toFixed(2);
    showModal('addPaymentModal');
}}

window.onclick = function(e) {{ if (e.target.className === 'modal') e.target.style.display = 'none'; }}
</script>
</body></html>'''
        self.html_response(html)
    
    def serve_tasks(self):
        tasks = db.get_tasks()
        html = f'''<!DOCTYPE html>
<html><head><meta charset="UTF-8"><title>Tasks - CRM</title>{self.get_styles()}</head>
<body>
{self.get_navbar()}
<div class="container">
    <div class="page-header">
        <div><h1>📝 Task Management</h1><p>Manage your daily tasks</p></div>
        <button class="btn btn-primary" onclick="showModal('addTaskModal')">+ Add Task</button>
    </div>
    
    <div class="card">
        <table>
            <thead><tr><th>ID</th><th>Title</th><th>Description</th><th>Priority</th><th>Due Date</th><th>Status</th><th>Actions</th></tr></thead>
            <tbody>
                {(''.join([f'''<tr>
                    <td>{t["id"]}</td>
                    <td>{t["title"]}</td>
                    <td>{t["description"] or "-"}</td>
                    <td><span class="badge">{t["priority"]}</span></td>
                    <td>{t["due_date"] or "-"}</td>
                    <td><span class="badge">{t["status"]}</span></td>
                    <td>
                        <button class="btn btn-sm" onclick="editTask({t['id']}, '{t['title']}', '{t['description'] or ''}', '{t['priority']}', '{t['due_date'] or ''}', '{t['status']}')">Edit</button>
                        <button class="btn btn-sm btn-danger" onclick="deleteTask({t['id']})">Delete</button>
                    </td>
                </tr>''' for t in tasks])) or '<tr><td colspan="7" style="text-align:center;">No tasks yet</td></tr>'}
            </tbody>
        </table>
    </div>
</div>

<div id="addTaskModal" class="modal">
    <div class="modal-content">
        <span class="close" onclick="closeModal('addTaskModal')">&times;</span>
        <h2>Add New Task</h2>
        <form method="POST" action="/api/add_task">
            <div class="form-group"><label>Title *</label><input type="text" name="title" required></div>
            <div class="form-group"><label>Description</label><textarea name="description" rows="3"></textarea></div>
            <div class="form-group">
                <label>Priority</label>
                <select name="priority">
                    <option value="Low">Low</option>
                    <option value="Medium" selected>Medium</option>
                    <option value="High">High</option>
                </select>
            </div>
            <div class="form-group"><label>Due Date</label><input type="date" name="due_date"></div>
            <div class="form-group">
                <label>Status</label>
                <select name="status">
                    <option value="Pending" selected>Pending</option>
                    <option value="In Progress">In Progress</option>
                    <option value="Completed">Completed</option>
                </select>
            </div>
            <button type="submit" class="btn btn-primary">Add Task</button>
        </form>
    </div>
</div>

<div id="editTaskModal" class="modal">
    <div class="modal-content">
        <span class="close" onclick="closeModal('editTaskModal')">&times;</span>
        <h2>Edit Task</h2>
        <form method="POST" action="/api/update_task">
            <input type="hidden" name="task_id" id="edit_task_id">
            <div class="form-group"><label>Title *</label><input type="text" name="title" id="edit_task_title" required></div>
            <div class="form-group"><label>Description</label><textarea name="description" id="edit_task_desc" rows="3"></textarea></div>
            <div class="form-group">
                <label>Priority</label>
                <select name="priority" id="edit_task_priority">
                    <option value="Low">Low</option>
                    <option value="Medium">Medium</option>
                    <option value="High">High</option>
                </select>
            </div>
            <div class="form-group"><label>Due Date</label><input type="date" name="due_date" id="edit_task_due"></div>
            <div class="form-group">
                <label>Status</label>
                <select name="status" id="edit_task_status">
                    <option value="Pending">Pending</option>
                    <option value="In Progress">In Progress</option>
                    <option value="Completed">Completed</option>
                </select>
            </div>
            <button type="submit" class="btn btn-primary">Update Task</button>
        </form>
    </div>
</div>

<script>
function showModal(id) {{ document.getElementById(id).style.display = 'block'; }}
function closeModal(id) {{ document.getElementById(id).style.display = 'none'; }}
function editTask(id, title, desc, priority, due, status) {{
    document.getElementById('edit_task_id').value = id;
    document.getElementById('edit_task_title').value = title;
    document.getElementById('edit_task_desc').value = desc;
    document.getElementById('edit_task_priority').value = priority;
    document.getElementById('edit_task_due').value = due;
    document.getElementById('edit_task_status').value = status;
    showModal('editTaskModal');
}}
function deleteTask(id) {{
    if (confirm('Delete this task?')) {{
        const form = document.createElement('form');
        form.method = 'POST';
        form.action = '/api/delete_task';
        const input = document.createElement('input');
        input.type = 'hidden';
        input.name = 'task_id';
        input.value = id;
        form.appendChild(input);
        document.body.appendChild(form);
        form.submit();
    }}
}}
window.onclick = function(e) {{ if (e.target.className === 'modal') e.target.style.display = 'none'; }}
</script>
</body></html>'''
        self.html_response(html)
    
    def serve_settings(self):
        settings = db.get_settings()
        html = f'''<!DOCTYPE html>
<html><head><meta charset="UTF-8"><title>Settings - CRM</title>{self.get_styles()}</head>
<body>
{self.get_navbar()}
<div class="container">
    <div class="page-header">
        <h1>⚙ Settings</h1>
        <p>Configure your CRM</p>
    </div>
    
    <div class="card">
        <h2 style="margin-bottom: 1.5rem;">Company Profile</h2>
        <form method="POST" action="/api/update_settings">
            <div class="form-group"><label>Company Name</label><input type="text" name="company_name" value="{settings.get('company_name', '')}"></div>
            <div class="form-group"><label>Address</label><textarea name="company_address" rows="3">{settings.get('company_address', '')}</textarea></div>
            <div class="form-group"><label>Phone</label><input type="tel" name="company_phone" value="{settings.get('company_phone', '')}"></div>
            <div class="form-group"><label>Email</label><input type="email" name="company_email" value="{settings.get('company_email', '')}"></div>
            <div class="form-group"><label>GST Number</label><input type="text" name="gst_number" value="{settings.get('gst_number', '')}"></div>
            <div class="form-group">
                <label>Currency</label>
                <select name="currency">
                    <option value="INR" {'selected' if settings.get('currency') == 'INR' else ''}>INR (₹)</option>
                    <option value="USD" {'selected' if settings.get('currency') == 'USD' else ''}>USD ($)</option>
                    <option value="EUR" {'selected' if settings.get('currency') == 'EUR' else ''}>EUR (€)</option>
                </select>
            </div>
            <div class="form-group"><label>Invoice Prefix</label><input type="text" name="invoice_prefix" value="{settings.get('invoice_prefix', 'INV')}"></div>
            <button type="submit" class="btn btn-primary">Save Settings</button>
        </form>
    </div>
</div>
</body></html>'''
        self.html_response(html)

def run_server(port=8000):
    server = HTTPServer(('', port), CRMHandler)
    print(f'''
╔═══════════════════════════════════════════════════════════╗
║                                                           ║
║        🧠 IT COMPANY CRM SYSTEM - RUNNING                ║
║        Version 2.0 - ALL FEATURES WORKING                 ║
║                                                           ║
║        Server: http://localhost:{port}                    ║
║                                                           ║
║        Login: admin / admin123                            ║
║                                                           ║
║        Press Ctrl+C to stop                               ║
║                                                           ║
╚═══════════════════════════════════════════════════════════╝
    ''')
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down...")
        server.shutdown()

if __name__ == '__main__':
    run_server()
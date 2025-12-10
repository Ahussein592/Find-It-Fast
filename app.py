import os
import sqlite3
from datetime import datetime
from flask import Flask, render_template, request, redirect, url_for, flash, abort
from werkzeug.utils import secure_filename

ALLOWED_EXTS = {'.png','.jpg','.jpeg','.gif','.webp'}

def get_db():
    conn = sqlite3.connect('app.db')
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    with get_db() as con, open('schema.sql','r') as f:
        con.executescript(f.read())

def ext_ok(filename):
    _, ext = os.path.splitext(filename.lower())
    return ext in ALLOWED_EXTS

def create_app():
    app = Flask(__name__)
    app.config['SECRET_KEY'] = os.environ.get('SECRET_KEY','devsecret')
    app.config['UPLOAD_FOLDER'] = os.environ.get('UPLOAD_FOLDER','static/uploads')
    app.config['MAX_CONTENT_LENGTH'] = int(os.environ.get('MAX_CONTENT_LENGTH','5242880'))

    @app.cli.command('init-db')
    def _init_db():
        init_db()
        print('DB initialized.')

    @app.route('/')
    def index():
        kind = request.args.get('kind','all')
        q = request.args.get('q','').strip()
        category = request.args.get('category','').strip()
        params = []
        where = ["status='active'"]
        if kind in ('lost','found'):
            where.append('kind=?'); params.append(kind)
        if q:
            where.append('(title LIKE ? OR description LIKE ?)'); params.extend([f'%{q}%', f'%{q}%'])
        if category:
            where.append('category=?'); params.append(category)
        sql = 'SELECT * FROM items'
        if where: sql += ' WHERE ' + ' AND '.join(where)
        sql += ' ORDER BY created_at DESC'
        with get_db() as con:
            items = con.execute(sql, params).fetchall()
            cats = con.execute("SELECT DISTINCT category FROM items WHERE status='active'").fetchall()
        return render_template('index.html', items=items, categories=[c['category'] for c in cats], sel={'kind':kind,'q':q,'category':category})

    @app.route('/lost/new', methods=['GET','POST'])
    def new_lost():
        if request.method == 'POST':
            title = request.form.get('title','').strip()
            description = request.form.get('description','').strip()
            category = request.form.get('category','').strip() or 'Other'
            location = request.form.get('location','').strip()
            dt = request.form.get('dt','').strip() or datetime.utcnow().isoformat()
            contact_email = request.form.get('contact_email','').strip()
            img = request.files.get('image')
            image_path = None
            if img and img.filename:
                if not ext_ok(img.filename):
                    flash('Invalid image type','danger'); return redirect(request.url)
                fn = datetime.utcnow().strftime('%Y%m%d%H%M%S_') + secure_filename(img.filename)
                save_path = os.path.join(app.config['UPLOAD_FOLDER'], fn)
                os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True); img.save(save_path); image_path = save_path
            if not title or not description or not location:
                flash('Title, description, and location are required','danger'); return redirect(request.url)
            with get_db() as con:
                con.execute('''INSERT INTO items(kind,title,description,category,location,dt,image_path,contact_email,verification_prompt,status,created_at,updated_at)
                               VALUES(?,?,?,?,?,?,?,?,?,'active',?,?)''',
                    ('lost',title,description,category,location,dt,image_path,contact_email,None,
                     datetime.utcnow().isoformat(), datetime.utcnow().isoformat()))
            flash('Lost item posted','success'); return redirect(url_for('index'))
        return render_template('post_lost.html')

    @app.route('/found/new', methods=['GET','POST'])
    def new_found():
        if request.method == 'POST':
            title = request.form.get('title','').strip()
            description = request.form.get('description','').strip()
            category = request.form.get('category','').strip() or 'Other'
            location = request.form.get('location','').strip()
            dt = request.form.get('dt','').strip() or datetime.utcnow().isoformat()
            contact_email = request.form.get('contact_email','').strip()
            verification_prompt = request.form.get('verification_prompt','').strip() or None
            img = request.files.get('image')
            image_path = None
            if img and img.filename:
                if not ext_ok(img.filename):
                    flash('Invalid image type','danger'); return redirect(request.url)
                fn = datetime.utcnow().strftime('%Y%m%d%H%M%S_') + secure_filename(img.filename)
                save_path = os.path.join(app.config['UPLOAD_FOLDER'], fn)
                os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True); img.save(save_path); image_path = save_path
            if not title or not description or not location:
                flash('Title, description, and location are required','danger'); return redirect(request.url)
            with get_db() as con:
                con.execute('''INSERT INTO items(kind,title,description,category,location,dt,image_path,contact_email,verification_prompt,status,created_at,updated_at)
                               VALUES(?,?,?,?,?,?,?,?,?,'active',?,?)''',
                    ('found',title,description,category,location,dt,image_path,contact_email,verification_prompt,
                     datetime.utcnow().isoformat(), datetime.utcnow().isoformat()))
            flash('Found item posted','success'); return redirect(url_for('index'))
        return render_template('post_found.html')

    @app.route('/item/<int:item_id>')
    def item_detail(item_id):
        with get_db() as con:
            item = con.execute('SELECT * FROM items WHERE id=?', (item_id,)).fetchone()
            if not item: abort(404)
            claims = con.execute('SELECT * FROM claims WHERE item_id=? ORDER BY created_at DESC', (item_id,)).fetchall()
        return render_template('detail.html', item=item, claims=claims)
    @app.route('/item/<int:item_id>/mark-found-request', methods=['POST'])
    def mark_found_request(item_id):
        reporter_email = request.form.get('reporter_email', '').strip()
        notes = request.form.get('notes', '').strip()

        with get_db() as con:
            item = con.execute('SELECT * FROM items WHERE id=?', (item_id,)).fetchone()
            if not item or item['kind'] != 'lost':
                flash('This item cannot be reported as found.', 'danger')
                return redirect(url_for('index'))

            con.execute(
                '''INSERT INTO found_reports(item_id, reporter_email, notes, created_at, status)
                   VALUES(?,?,?,?,?)''',
                (
                    item_id,
                    reporter_email,
                    notes,
                    datetime.utcnow().isoformat(),
                    'pending'
                )
            )

        flash('Thank you! Your report has been sent to the moderators.', 'success')
        return redirect(url_for('item_detail', item_id=item_id))

    @app.route('/item/<int:item_id>/claim', methods=['POST'])
    def claim_item(item_id):
        claimant_email = request.form.get('claimant_email','').strip()
        answer = request.form.get('answer','').strip()
        proof_text = request.form.get('proof_text','').strip()
        with get_db() as con:
            item = con.execute('SELECT * FROM items WHERE id=? AND status="active"', (item_id,)).fetchone()
            if not item or item['kind'] != 'found':
                flash('Item not claimable','danger'); return redirect(url_for('index'))
            con.execute('''INSERT INTO claims(item_id, claimant_email, answer, proof_text, created_at, status)
                           VALUES(?,?,?,?,?,?)''',
                        (item_id, claimant_email, answer, proof_text, datetime.utcnow().isoformat(), 'pending'))
        flash('Claim submitted. A moderator will review.','success')
        return redirect(url_for('item_detail', item_id=item_id))

    @app.route('/admin')
    def admin():
        # super-light password gate for demo only
        pw = request.args.get('pw', '')
        if pw != os.environ.get('ADMIN_PASSWORD', 'changeme'):
            return render_template('admin_gate.html'), 401
        with get_db() as con:
            items = con.execute('SELECT * FROM items ORDER BY created_at DESC').fetchall()
            claims = con.execute(
                'SELECT c.*, i.title as item_title FROM claims c JOIN items i ON i.id=c.item_id ORDER BY c.created_at DESC'
            ).fetchall()
            found_reports = con.execute(
                '''SELECT fr.*, i.title AS item_title
                   FROM found_reports fr
                   JOIN items i ON i.id = fr.item_id
                   ORDER BY fr.created_at DESC'''
            ).fetchall()
        return render_template('admin.html', items=items, claims=claims, found_reports=found_reports, pw=pw)

    @app.route('/admin/item/<int:item_id>/status/<state>', methods=['POST'])
    def admin_set_status(item_id, state):
        pw = request.args.get('pw','')
        if pw != os.environ.get('ADMIN_PASSWORD','changeme'): abort(401)
        if state not in ('active','claimed','hidden','archived'): abort(400)
        with get_db() as con:
            con.execute('UPDATE items SET status=?, updated_at=? WHERE id=?', (state, datetime.utcnow().isoformat(), item_id))
        flash(f'Item {item_id} -> {state}','success'); return redirect(url_for('admin', pw=pw))
    @app.route('/admin/found-report/<int:report_id>/<action>', methods=['POST'])
    def admin_handle_found_report(report_id, action):
        pw = request.args.get('pw', '')
        if pw != os.environ.get('ADMIN_PASSWORD', 'changeme'):
            abort(401)

        if action not in ('approve', 'reject'):
            abort(400)

        with get_db() as con:
            rep = con.execute('SELECT * FROM found_reports WHERE id=?', (report_id,)).fetchone()
            if not rep:
                abort(404)

            if action == 'approve':
                # Convert the linked item from lost -> found if still lost
                item = con.execute('SELECT * FROM items WHERE id=?', (rep['item_id'],)).fetchone()
                if item and item['kind'] == 'lost':
                    con.execute(
                        'UPDATE items SET kind=?, updated_at=? WHERE id=?',
                        ('found', datetime.utcnow().isoformat(), rep['item_id'])
                    )
                new_status = 'approved'
            else:
                new_status = 'rejected'

            con.execute('UPDATE found_reports SET status=? WHERE id=?', (new_status, report_id))

        flash(f'Found report {action}d.', 'success')
        return redirect(url_for('admin', pw=pw))
    @app.route('/admin/item/<int:item_id>/convert-to-found', methods=['POST'])
    def admin_convert_to_found(item_id):
        pw = request.args.get('pw', '')
        if pw != os.environ.get('ADMIN_PASSWORD', 'changeme'):
            abort(401)

        with get_db() as con:
            con.execute(
                'UPDATE items SET kind=?, updated_at=? WHERE id=?',
                ('found', datetime.utcnow().isoformat(), item_id)
            )

        flash(f'Item {item_id} converted to Found.', 'success')
        return redirect(url_for('admin', pw=pw))

    return app

app = create_app()

if __name__ == '__main__':
    if not os.path.exists('app.db'):
        init_db()
    app.run(debug=True, host='0.0.0.0', port=5000)

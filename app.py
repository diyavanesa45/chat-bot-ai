from flask import Flask, render_template, request, session, redirect, url_for
from flask_socketio import SocketIO, emit
import uuid

app = Flask(__name__)
app.secret_key = 'secret_key_123'
socketio = SocketIO(app, cors_allowed_origins="*")

# Store connected users and admin
users = {}
admin_sid = None


@app.route('/')
def login():
    return render_template('login.html')


@app.route('/login', methods=['POST'])
def handle_login():
    role = request.form.get('role')
    user_id = request.form.get('user_id', '').strip()

    if role == 'user' and not user_id:
        return redirect(url_for('login'))

    session['role'] = role
    session['user_id'] = user_id if role == 'user' else 'admin'
    return redirect(url_for(role))


@app.route('/admin')
def admin():
    if session.get('role') != 'admin':
        return redirect(url_for('login'))
    return render_template('admin.html', user_id=session['user_id'])


@app.route('/user')
def user():
    if session.get('role') != 'user':
        return redirect(url_for('login'))
    return render_template('user.html', user_id=session['user_id'])


@socketio.on('connect')
def handle_connect():
    print(f"New connection: {request.sid}")
    role = session.get('role')
    user_id = session.get('user_id')

    if role == 'admin':
        global admin_sid
        admin_sid = request.sid
        emit('status', {'message': 'You are connected as admin'})
    elif role == 'user':
        users[user_id] = request.sid
        emit('status', {'message': f'You are connected as user {user_id}'})
        if admin_sid:
            emit('new_user', {'user_id': user_id}, room=admin_sid)


@socketio.on('disconnect')
def handle_disconnect():
    print(f"Disconnected: {request.sid}")
    role = session.get('role')
    user_id = session.get('user_id')

    if role == 'admin':
        global admin_sid
        admin_sid = None
    elif role == 'user' and user_id in users:
        del users[user_id]
        if admin_sid:
            emit('user_disconnected', {'user_id': user_id}, room=admin_sid)


@socketio.on('admin_message')
def handle_admin_message(data):
    print(f"Admin message to {data['user_id']}")
    print(f"Current users: {users}")

    if request.sid == admin_sid and data['user_id'] in users:
        # Send to user
        emit('message', {
            'from': 'admin',
            'text': data['text'],
            'timestamp': data['timestamp']
        }, room=users[data['user_id']])

        # Send back to admin
        emit('message', {
            'from': 'admin',
            'text': data['text'],
            'timestamp': data['timestamp'],
            'self': True
        }, room=admin_sid)


@socketio.on('user_message')
def handle_user_message(data):
    user_id = session.get('user_id')
    print(f"User {user_id} sent message")

    if user_id and admin_sid:
        emit('message', {
            'from': user_id,
            'text': data['text'],
            'timestamp': data['timestamp']
        }, room=admin_sid)


if __name__ == '__main__':
    socketio.run(app, debug=True,allow_unsafe_werkzeug=True)
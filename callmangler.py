#!/usr/bin/env python3

from flask import Flask, Response, render_template, make_response, render_template_string, request, current_app, g, send_from_directory
from werkzeug.routing import BaseConverter
import datetime
import yaml
import sqlite3
import json
import base64
import re
import urllib
import time

class RegexConverter(BaseConverter):
	def __init__(self, url_map, *items):
		super(RegexConverter, self).__init__(url_map)
		self.regex = items[0]

app = Flask(__name__)
app.url_map.converters['regex'] = RegexConverter

#
# Config
#

with open('config.yaml', 'r') as file:
	config = yaml.safe_load(file)
	app.config.update(config)

#
# Database setup
#

def db_get():
	if 'db' not in g:
		g.db = sqlite3.connect(
			app.config['database'],
			detect_types=sqlite3.PARSE_DECLTYPES
		)
		g.db.row_factory = sqlite3.Row

	return g.db

def db_close(e=None):
	db = g.pop('db', None)

	if db is not None:
		db.close()

app.teardown_appcontext(db_close)

def get_phone_address(phoneid):
	db = db_get()
	cursor = db.cursor()
	cursor.execute('SELECT addresses FROM devices WHERE mac = ?', (phoneid,))
	address = json.loads(cursor.fetchone()['addresses'])[0]
	cursor.close()
	db.commit()

	return address

def send_key(phoneid, key):
	address = get_phone_address(phoneid)
	url = 'http://{0}/CGI/Execute'.format(address)

	auth = urllib.request.HTTPPasswordMgrWithDefaultRealm()
	auth.add_password(None, url, 'someuser', 'somepassword')
	auth_handler = urllib.request.HTTPBasicAuthHandler(auth)
	opener = urllib.request.build_opener(auth_handler)
	urllib.request.install_opener(opener)

	data = "XML=<CiscoIPPhoneExecute><ExecuteItem URL=\"Key:{0}\"/></CiscoIPPhoneExecute>".format(key).encode('utf-8')
	req = urllib.request.Request(url, data=data)
	urllib.request.urlopen(req)

#
# Request handlers
#

@app.route('/')
def handle_root():
	return 'Hi, this is Call Mangler!'

@app.route('/favicon.ico')
def handle_favicon():
	# I got annoyed at the constant 404s in the log
	return Response(base64.b64decode('AAABAAEAAQEAAAEAIAAwAAAAFgAAACgAAAABAAAAAgAAAAEAIAAAAAAABAAAAAAAAAAAAAAAAAAAAAAAAAD/////AAAAAA=='), mimetype='image/x-icon')

@app.route('/asterisk/config/pjsip')
def handle_asterisk_pjsip():
	render = render_template('pjsip.conf')

	response = Response(render)
	response.headers['Content-Type'] = 'text/plain; charset=utf-8'
	return response

@app.route('/asterisk/config/extensions')
def handle_asterisk_extensions():
	render = render_template('extensions.conf')

	response = Response(render)
	response.headers['Content-Type'] = 'text/plain; charset=utf-8'
	return response

@app.route('/manage')
@app.route('/manage/<phoneid>')
def handle_manage(phoneid = None):
	db = db_get()
	cursor = db.cursor()
	cursor.execute('SELECT mac, deviceid, model, addresses, DATETIME(updated, \'localtime\') AS updated FROM devices')

	columns = [desc[0] for desc in cursor.description]
	rows = cursor.fetchall()
	result = [dict(zip(columns, row)) for row in rows]

	for r in result:
		r["addresses"] = json.loads(r["addresses"])
		r["updated"] = datetime.datetime.strptime(r["updated"], '%Y-%m-%d %H:%M:%S')
		r["stale"] = r["updated"] < (datetime.datetime.now() - datetime.timedelta(minutes = 5))

	cursor.close()
	db.commit()

	if phoneid:
		return render_template('manage-device.html', db=result, phoneid=phoneid)
	else:
		return render_template('manage.html', db=result)

@app.route('/manage/<phoneid>/reboot')
def handle_manage_reboot(phoneid):
	keys =[
		'NavBack',
		'NavBack',
		'NavBack',
		'Settings',
		'KeyPadStar',
		'KeyPadStar',
		'KeyPadPound',
		'KeyPadStar',
		'KeyPadStar'
	]

	for key in keys:
		send_key(phoneid, key)
		time.sleep(0.2)

	return render_template_string('command sent to device')

@app.route('/manage/<phoneid>/screenshot')
def handle_manage_screenshot(phoneid):
	address = get_phone_address(phoneid)
	url = 'http://{0}/CGI/Screenshot'.format(address)

	auth = urllib.request.HTTPPasswordMgrWithDefaultRealm()
	auth.add_password(None, url, 'someuser', 'somepassword')
	handler = urllib.request.HTTPBasicAuthHandler(auth)
	opener = urllib.request.build_opener(handler)

	response = opener.open(url)

	return Response(response.read(), mimetype=response.headers['Content-Type'])

@app.route('/manage/<phoneid>/sendkey/<key>')
def handle_manage_sendkey(phoneid, key):
	send_key(phoneid, key)
	return render_template_string('key sent to device')


# Provisioning stuff

@app.route('/SEP<regex("[a-f,A-F,0-9]{12}"):mac>.cnf.xml')
def handle_sepmac(mac):
	mac = mac.lower()

	if not mac in app.config['users']:
		return render_template_string('No config here for you...', errorCode='404'), 404

	# Bit of a hack and totally not a proper security fix, but the phones don't
	# send any user agent, at least try to prevent accidentally disclosing
	# credentials, also only update the phone's IP if we think this may have been
	# a phone.
	if request.headers.get('User-Agent') or request.headers.get('Accept') or request.headers.get('Connection'):
		show_credentials = False
	else:
		show_credentials = True

		db = db_get()
		cursor = db.cursor()
		cursor.execute('REPLACE INTO devices("mac", "addresses") VALUES(?, ?)', (
				mac,
				json.dumps([request.remote_addr])
			)
		)
		db.commit()

	render = render_template(
		'sepmac.cnf.xml',
		phone_id = mac.lower(),
		epoch_time = int(time.time()),
		show_credentials = show_credentials
	)

	response = Response(render)
	response.headers['Content-Type'] = 'text/xml; charset=utf-8'
	return response

@app.route('/<regex("(term|sip|SIP)\d{2,4}.*"):version>.loads')
@app.route('/<regex("load\d{3}"):version>.txt')
@app.route('/<regex("(jar|cnu|apps|dsp|cvm)\d{2}.*"):version>.sbn')
@app.route('/<regex("(dkern|kern|rootfs|sboot|skern)\d{4}.*"):version>.sebn')
@app.route('/<regex("B\d{3}.*"):version>.SBN')
def handle_firmware(version):
	match = re.search(r'\d+', request.path)
	version = match.group()

	if int(version) == 16:
		model = '7916'
	elif int(version) in [42, 62, 404, 434]:
		model = '7942-7962'
	elif int(version) in [45, 65, 435, 436]:
		model = '7945-7965'
	elif int(version) in [75, 437]:
		model = '7975'
	elif int(version) in [8961, 540]:
		model = '8961'
	else:
		return render_template_string('Unsupported phone/firmware', errorCode='404'), 404

	return send_from_directory('firmware/' + model, request.path.strip("/"))

@app.route('/directory.xml')
@app.route('/directory<regex("[\d]*"):dirid>.xml')
def handle_directory(dirid = None):
	if request.args.get('name'):
		display = 'menu'
	else:
		display = 'content'

	render = render_template(
		'directory.xml',
		display=display
	)

	response = Response(render)
	response.headers['Content-Type'] = 'text/xml; charset=utf-8'
	return response

@app.route('/softkeys.xml')
def handle_softkeys():
	render = render_template(
		'softkeys.xml'
	)

	response = Response(render)
	response.headers['Content-Type'] = 'text/xml; charset=utf-8'
	return response

@app.route('/dialplan.xml')
def handle_dialplan():
	render = render_template(
		'dialplan.xml'
	)

	response = Response(render)
	response.headers['Content-Type'] = 'text/xml; charset=utf-8'
	return response

@app.route('/authorize')
def handle_authorize():
	response = Response(response='AUTHORIZED', status=200, mimetype='text/plain')
	response.headers['Content-Type'] = 'text/xml; charset=utf-8'
	return response

@app.route('/English_United_States/<filename>')
@app.route('/gh-sip.jar')
def handle_locale_config(filename = None):
	if not filename:
		filename = request.path.rsplit('/', 1)[-1]

	return send_from_directory('locale/english_united_states', filename)

@app.route('/United_States/<filename>')
@app.route('/g<toneid>-sip.jar')
def handle_locale_tone(filename = None, toneid = None):
	if not filename:
		filename = request.path.rsplit('/', 1)[-1]

	return send_from_directory('locale/united_states', filename)

@app.route('/Desktops/<size>/wallpaper.png')
def handle_wallpaper(size):
	return send_from_directory('wallpapers', size + '.png')

if __name__ == '__main__':
	app.run()

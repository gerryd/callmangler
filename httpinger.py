#! /usr/bin/env python3

import sqlite3
import requests
import time
import json
from datetime import datetime

DB_NAME = 'database.sqlite'

def get_devices():
	conn = sqlite3.connect(DB_NAME)
	cursor = conn.cursor()
	cursor.execute('SELECT mac, addresses FROM devices ORDER BY updated DESC')
	rows = cursor.fetchall()
	conn.close()
	return rows

def update_device(mac, addresses):
	conn = sqlite3.connect(DB_NAME)
	cursor = conn.cursor()

	cursor.execute('''
		UPDATE devices
		SET addresses = ?, updated = ?
		WHERE mac = ?
	''', (json.dumps(addresses), datetime.now().strftime("%Y-%m-%d %H:%M:%S"), mac))

	conn.commit()
	conn.close()

def check_address(address, mac):
	print(f"[{datetime.now():%Y-%m-%d %H:%M:%S}] checking {address} for {mac}... ", end='')

	try:
		response = requests.get(f'http://{address}', timeout=3)
		print(f"OK")

		# check if the MAC address is in the response body
		return mac.upper() in response.text
	except (requests.exceptions.RequestException, requests.exceptions.Timeout):
		print(f"fail")
		return False

def main():
	while True:
		devices = get_devices()

		for mac, addresses in devices:
			if not addresses or addresses == "":
				continue

			addresses = json.loads(addresses)
			updated = False
			new_addresses = []

			for address in addresses:
				if check_address(address, mac):
					new_addresses.append(address)
					updated = True

			if updated:
				update_device(mac, new_addresses)

		print(f"[{datetime.now():%Y-%m-%d %H:%M:%S}] sleep(30)")

		time.sleep(30)

if __name__ == '__main__':
	try:
		main()
	except KeyboardInterrupt:
		exit()

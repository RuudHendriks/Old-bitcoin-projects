import pprint
import requests
import json
import base64
import hmac
import hashlib
import time
from threading import Thread
import queue
import settings1 as settings
import random

#pp = pprint.PrettyPrinter(indent=2, width=79, compact=False)

#md = settings.md['fine']
#cd = settings.cd['fine']

#ed = exchange data multidimensional dictionary
#ed = settings.ed['fine']
#mp = settings.mp

class fine:

	def paircorr(pair, function, check = 'yes'):
		pair = {0: pair[0:3], 1: pair[3:6]}
		if check == 'yes' and (pair[0] not in settings.mp or pair[1] not in settings.mp):
			return 0
		if function == 'normalize':
			return pair[0] + '_' + pair[1]
		if function == 'order':
			if pair[0] in settings.mp and pair[1] in settings.mp:
				result = {}
				if settings.mp[pair[0]] > settings.mp[pair[1]]:
					result['primary'] = pair[1]
					result['secondary'] = pair[0]
					result['inv'] = 1
					result['base'] = pair[0]
					result['quote'] = pair[1]
				if settings.mp[pair[0]] < settings.mp[pair[1]]:
					result['primary'] = pair[0]
					result['secondary'] = pair[1]
					result['inv'] = 0
					result['base'] = pair[1]
					result['quote'] = pair[0]
			else:
				print('fine paircorr none in mp')
				return 0
			return result
		if function == 'split':
			result = {'one': one, 'two': two}
			return result

	def call(method, auth = 0, params = {}):
		url = 'https://api.bitfinex.com/v1/'
		if auth == 0:
			url = (url + method)
			if params != None:
				url += '/' + params
			try:
				data = requests.get(url)
			except Exception as e:
				print('fine call request error')
				print(e)
				data = 0
			try:
				result = data.json()
			except Exception as e:
				if data != 0 and data != None and int(str(data.status_code)[:1]) != 5 and result['error'] != 'ERR_RATE_LIMIT':
					print('fine call error 1')
					print(url)
					print(data)
					print(e)
				result = 0
			if result != 0 and result != None and 'error' in result:
				if result['error'] != 'ERR_RATE_LIMIT':
					print('fine call error 2')
					print(data)
				result = 0
		data = None
		if auth == 1:
			params.update({'nonce': str(time.time() * 1000), 'request': '/v1/' + method})
			j = json.dumps(params)
			payload = base64.standard_b64encode(j.encode('utf8'))
			h = hmac.new(settings.ed['fine']['secret'].encode('utf8'), payload, hashlib.sha384)
			signature = h.hexdigest()
			data = {
				"X-BFX-APIKEY": settings.ed['fine']['key'] ,
				"X-BFX-SIGNATURE": signature,
				"X-BFX-PAYLOAD": payload
			}
			r = requests.post(url + method, headers = data, verify = True)
			try:
				result = r.json()
			except Exception as e:
				print('fine auth call error')
				print(r)
				print(e)
				result = 0
			r = None
		return result

	def info(md, cd):
		result = {'md': md, 'cd': cd, 'pairs': []}
		data = fine.call('symbols_details', 0, None)
		error = 0
		if data != 0 and 'error' not in data:
			for val in data:
				pair = fine.paircorr(val['pair'], 'order')
				if pair != 0 and pair['primary'] in settings.mp and pair['secondary'] in settings.mp:
					if pair['primary'] not in result['md']['pairs']:
						result['md']['pairs'][pair['primary']] = {}
					if pair['secondary'] not in result['md']['pairs'][pair['primary']]:
						result['md']['pairs'][pair['primary']][pair['secondary']] = {}
					result['md']['pairs'][pair['primary']][pair['secondary']].update({'name': val['pair'], 'decimals': val['price_precision'], 'min_amount': val['minimum_order_size'], 'fee': 0.002})
					if pair['primary'] not in result['md']['currencies']:
						result['md']['currencies'].update({pair['primary']: {'name': pair['quote'], 'fee': 0}})
					result['md']['currencies'][pair['primary']].update({'name': pair['quote']})
					if pair['secondary'] not in result['md']['currencies']:
						result['md']['currencies'].update({pair['secondary']: {'name': pair['base'], 'fee': 0}})
					result['md']['currencies'][pair['secondary']].update({'name': pair['base']})
					if pair['quote'] not in result['cd']['currencies']:
						result['cd']['currencies'][pair['quote']] = {}
					result['cd']['currencies'][pair['quote']].update({'name': pair['primary']})
					if pair['base'] not in result['cd']['currencies']:
						result['cd']['currencies'][pair['base']] = {}
					result['cd']['currencies'][pair['base']].update({'name': pair['secondary']})
					if val['pair'] not in result['cd']['pairs']:
						result['cd']['pairs'][val['pair']] = {'primary': pair['primary'], 'secondary': pair['secondary']}
		else:
			print('fine info symbols details error')
			print(data)
			error = 1
		data = None
		# replace by volume from ticker! (should be the same value, make sure its in secondary value?)
		keys = list(result['cd']['pairs'])
		random.shuffle(keys)
		for key, val in result['cd']['pairs'].items():
			if val['primary'] not in result['md']['pairs'] and val['secondary'] not in result['md']['pairs'][val['primary']]:
				data = fine.call('stats', 0, key)
				try:
					pair = fine.paircorr(key, 'order')
					result['md']['pairs'][pair['primary']][pair['secondary']].update({'vol': data[0]['volume']})
				except:
					print('fine info vol error')
					print(data)
					print(key)
					error = 1
		data = None
		for key, val in result['cd']['currencies'].items():
			if 'full' in val:
				data = fine.call('deposit/new', 1, {'method': val['full'], 'wallet_name': 'exchange'})
				if data == 0 or data == None:
					print('fine info fees error')
					print(data)
					error = 1
				else:
					result['md']['currencies'][result['cd']['currencies'][key]['name']].update({'address': data['address']})
		return result, error

	def multitick(pairs):
		q = queue.Queue()
		result = {}
		threads = []
		error = 0
		for name, pair in pairs.items():
			t = Thread(target = fine.tick, args = ({name: pair}, q))
			t.start()
			threads.append(t)
		for t in threads:
			data = q.get()
			if data != 0:
				for primary, primarydata in data.items():
					if primary not in result:
						result.update({primary: primarydata})
					else: 
						for secondary, secondarydata in primarydata.items():
							result[primary].update({secondary: secondarydata})

			else:
				error = 1
			t.join(5)
		return result, error

	def tick(pairs, q):
		result = {}
		for name, pair in pairs.items():
			data = fine.call('pubticker', 0, name)
			if data != 0 and data != None:
				now = int(time.time())
				if pair['primary'] not in result:
					result.update({pair['primary']: {}})
				result[pair['primary']].update({pair['secondary']: {now: {'fine': {'time': int(time.time()), 'buy': data['bid'], 'sell': data['ask'], 'last': data['last_price']}}}})
		q.put(result)
		return

	def book(pair):
		data = fine.call('book', 0, md['pairs'][pair['primary']][pair['secondary']]['name'])
		if 'message' in data:
			print('fine pair error')
			print(data)
			result = 0
		else:
			result = {'buy': {}, 'sell': {}}
			count = 0
			while(count < 10):
				result['buy'].update({data['bids'][count]['price']: data['bids'][count]['amount']})
				result['sell'].update({data['asks'][count]['price']: data['asks'][count]['amount']})
				count = count + 1
		return result

	def balance():
		data = fine.call('balances', 1)
		if 'message' in data:
			print('fine balance error')
			print(data)
			result = 0
		else:
			result = {}
			for val in data:
				if val['type'] == 'exchange' and float(val['amount']) > 0:
					result.update({val['currency']: val['available']})
		return result

	def trade(pair, order, amount, rate):
		data = fine.call('order/new', 1, {'symbol': md['pairs'][pair['primary']][pair['secondary']]['name'], 'amount': str(amount), 'price': str(rate), 'exchange': 'bitfinex', 'side': order, 'type': 'exchange limit'})
		if 'message' in data:
			print('fine trade error')
			print(pair, ';', order, ';', amount, ';', rate)
			print(data)
			result = 0
		if 'order_id' in data:
			result = {'order_id': data['order_id'], 'remaining': data['remaining_amount']}
		return result

	def order(order_id):
		data = fine.call('order/status', 1, {'order_id': int(order_id)})
		if 'message' in data:
			print('fine order error')
			print(data)
			result = 0
		else:
			result = {}
			result.update({'pair': cd['pairs'][data['symbol']], 'rate': data['price'], 'order': data['side'], 'total': data['original_amount'], 'remaining': data['remaining_amount']})
		return result

	def cancel(order_id):
		data = fine.call('order/cancel', 1, {'order_id': int(order_id)})
		if 'message' in data:
			print('fine cancel error')
			print(data)
			result = 0
		else:
			result = 1
		return result
		
	def withdraw(currency, amount, address):
		data = fine.call('withdraw', 1, {'amount': str(amount), 'address': address, 'withdraw_type': cd['currencies'][currency]['full'], 'walletselected': 'exchange'})
		if 'message' in data:
			print('fine withdraw error')
			print(currency, ';', amount, ';', address)
			print(data)
			result = 0
		else:
			result = 1
		return result

	def active():
		data = fine.call('orders', 1)
		if 'message' in data:
			print('fine active error')
			print(data)
			result = 0
		else:
			result = {}
			for val in data:
				result.update({val['id']: {'pair': cd['pairs'][val['symbol']], 'rate': val['price'], 'order': val['side'], 'amount': val['remaining_amount']}})
		return result

#info = fine.info()
#md.update(info['md'])
#cd.update(info['cd'])
#pp.pprint(md)
#pp.pprint(cd)
#pp.pprint(fine.tick([{'primary': 'btc', 'secondary': 'ltc'}, {'primary': 'btc', 'secondary': 'eth'}]))
#pp.pprint(fine.book({'primary': 'btc', 'secondary': 'ltc'}))
#pp.pprint(fine.balance())
#pp.pprint(fine.trade({'primary': 'btc', 'secondary': 'ltc'}, 'buy', 0.1, 0.004))
#pp.pprint(fine.order('1625570813'))
#pp.pprint(fine.active()) 
#pp.pprint(fine.cancel('1625570813'))
#pp.pprint(fine.withdraw('btc', 0.01749029, '17cZwvTP8KxmqxDxs7sPsEMkvnbK1QBUnQ'))

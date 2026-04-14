import time
import urllib.request
import http.client
import json
import pprint
import hashlib
import hmac
import settings1 as settings

#pp = pprint.PrettyPrinter(indent=2, width=79)
#: {'btc': {'fee': 0.001}}, {'ltc': {'fee': 0.001}}, {'eth': 0.01}, {'nmc': 0.1}, {'ppc': 0.1}, {'dsh': 0.01}
#md = settings.md['btce']
#cd = settings.cd['btce']
#ed = settings.ed['btce']
#mp = settings.mp

class btce:

	def paircorr(pair, function, check = 'yes'):
		pair = pair.split('_')
		if check == 'yes' and (pair[0] not in settings.mp or pair[1] not in settings.mp):
			return 0
		if function == 'normalize':
			return one + '_' + two
		if function == 'order':
			if pair[0] in settings.mp and pair[1] in settings.mp:
				result = {}
				if settings.mp[pair[0]] > settings.mp[pair[1]]:
					result['primary'] = pair[1]
					result['secondary'] = pair[0]
					result['quote'] = pair[1]
					result['base'] = pair[0]
					result['inv'] = 1
				if settings.mp[pair[0]] < settings.mp[pair[1]]:
					result['primary'] = pair[0]
					result['secondary'] = pair[1]
					result['quote'] = pair[0]
					result['base'] = pair[1]
					result['inv'] = 0
			else:
				print('btce paircorr none in mp')
				return 0
			return result
		if function == 'split':
			result = {'one': one, 'two': two}
			return result

	def call(method, auth = 0, params = {}):
		if auth == 0:
			params = urllib.parse.urlencode(params)
			url = str('https://wex.nz/api/3/' + method)
			try:
				data = urllib.request.urlopen(url)
				result = data.read()
				result = result.decode('ascii')
				result = json.loads(result)
				data.close()
				data = None
			except Exception as e:
				if str(e)[:12] != 'HTTP Error 5':
					print('btce connection error', url, params)
					print(e)
				result = None
			return result
		if auth == 1:
			params['nonce'] = str(int(time.time()))
			params['method'] = method
			params = urllib.parse.urlencode(params)
			sign = hmac.new(settings.ed['btce']['secret'].encode(), params.encode(), hashlib.sha512)
			sign = sign.hexdigest()
			headers = {"Content-type" : "application/x-www-form-urlencoded",
				"Key" : settings.ed['btce']['key'],
				"Sign" : sign}
			data = http.client.HTTPSConnection("wex.nz")
			data.request("POST", "/tapi", params, headers)
			response = data.getresponse().read().decode()
			result = json.loads(response)
			data.close()
			data = None
			result = None
			return result

	def info(md, cd):
		data = btce.call('info')
		if data != None:
			error = 0
			result = {'md': md, 'cd': cd}
			for key, val in data['pairs'].items():
				pair = btce.paircorr(key, 'order')
				if pair != 0:
					if pair['primary'] not in result['md']['pairs']:
						result['md']['pairs'][pair['primary']] = {}
					if pair['secondary'] not in result['md']['pairs'][pair['primary']]:
						result['md']['pairs'][pair['primary']][pair['secondary']] = {}
					result['md']['pairs'][pair['primary']][pair['secondary']].update({'decimals': val['decimal_places'], 'min_rate': val['min_price'], 'max_rate': val['max_price'], 'min_amount': val['min_amount'], 'fee': val['fee'], 'inv': 0, 'name': key, 'primary': pair['primary'], 'secondary': pair['secondary']})
					if pair['primary'] not in result['md']['currencies']:
						result['md']['currencies'][pair['primary']] = {}
					result['md']['currencies'][pair['primary']].update({'name': pair['quote']})
					if pair['secondary'] not in result['md']['currencies']:
						result['md']['currencies'][pair['secondary']] = {}
					result['md']['currencies'][pair['secondary']].update({'name': pair['base']})
					if key not in result['cd']['pairs']:
						result['cd']['pairs'][key] = {'primary': pair['primary'], 'secondary': pair['secondary']}
					if pair['quote'] in settings.mp:
						if pair['quote'] not in result['cd']['currencies']:
							result['cd']['currencies'][pair['quote']] = {}
						result['cd']['currencies'][pair['primary']].update({'name': pair['primary']})
					if pair['base'] in settings.mp:
						if pair['base'] not in result['cd']['currencies']:
							result['cd']['currencies'][pair['base']] = {}
						result['cd']['currencies'][pair['base']].update({'name': pair['secondary']})	
		else:
			print('btce info error')
			print(data)
			result = 0
			error = 1
		return result, error

	def multitick(pairs):
		return btce.tick(pairs)

	def tick(pairs):
		method = 'ticker/'
		for val in pairs:
			method += val + '-'
		method = method[:-1]
		data = btce.call(method)
		if data == None or data == 0:
			result = 0
			error = 1
		else:
			now = int(time.time())
			result = {}
			for key, val in data.items():
				pair = btce.paircorr(key, 'order')
				if pair['primary'] not in result:
					result[pair['primary']] = {}
				result[pair['primary']][pair['secondary']] = {now: {'btce': {'buy': val['buy'], 'sell': val['sell'], 'last': val['last'], 'vol': val['vol'], 'time': val['updated']}}}
			error = 0
		return result, error

	def book(pair):
		method = 'depth/'
		data = btce.call(method + md['pairs'][pair['primary']][pair['secondary']]['name'])
		result = {}
		for key, value in data[md['pairs'][pair['primary']][pair['secondary']]['name']].items():
			if key == 'asks':
				result['sell'] = dict(value[:10])
			if key == 'bids':
				result['buy'] = dict(value[:10])
		result['time'] = str(int(time.time()))
		return result

	def balance():
		data = btce.call('getInfo', 1)
		if data['success'] is 1:
			result = {}
			for key, val in data['return']['funds'].items():
				if key not in cd['currencies']:
					result[key] = val
				else:
					result[cd['currencies'][key]['name']] = val
			result['time'] = data['return']['server_time']
		else:
			print("Could not get btce info:")
			print(data)
			result = 0
		return result

	def trade(pair, order, rate, amount):
		params = {}
		params['pair'] = md['pairs'][pair['primary']][pair['secondary']]['name']
		params['type'] = order
		params['rate'] = rate
		params['amount'] = amount
		data = btce.call('Trade', 1, params)
		if data['success'] is 1:
			result = {}
			result['order_id'] = data['return']['order_id']
			result['remaining'] = data['return']['remains']
		else:
			print('btce trade order error')
			print(data)
			result = 0
		return result

	def cancel(order_id):
		params = {}
		params['order_id'] = order_id
		data = btce.call('CancelOrder', 1, params)
		if data['success'] is 1:
			result = 1
		else:
			print('btce cancel error')
			print(data)
			result = 0
		return result

	def order(order_id):
		params= {}
		params['order_id'] = order_id
		data = btce.call('OrderInfo', 1, params)
		if data['success'] is 1:
			result = {}
			result['total'] = data['return'][str(order_id)]['start_amount']
			result['remaining'] = data['return'][str(order_id)]['amount']
			result['rate'] = data['return'][str(order_id)]['rate']
			result['pair'] = data['return'][str(order_id)]['pair']
			result['order'] = data['return'][str(order_id)]['type']
			if data['return'][str(order_id)] is 0:
				result['status'] = 'active'
			else:
				result['status'] = 'inactive' 
		else:
			print('btce order error')
			print(data)
		return result

	def withdraw(currency, amount, destination):
		params = {}
		params['coinName'] = md['currencies'][currency]['name']
		params['amount'] = amount
		params['address'] = destination
		data = btce.call('WithdrawCoin', 1, params)
		print(data)
		if data['success'] is 1:
			result = data['return']['amountSent']
		else:
			print('Btce withdraw error')
			print(data)
			result = 0
		return result

	def active():
		data = btce.call('ActiveOrders', 1)
		if data['success'] == 1:
			result = {}
			for key, val in data['return'].items():
				pair = btce.paircorr(val['pair'])
				result = {'order_id': key, 'pair': {'primary': pair['primary'], 'secondary': pair['secondary']}, 'order': val['type'], 'amount': val['amount'], 'rate': val['rate'], 'time': val['timestamp_created']}
		elif data['success'] == 0 and data['error'] == 'no orders':
			result = 0
		else:
			print('btce active error')
			print(data)
			result = 0
		return result

#data = btce.info()
#pp.pprint(data)
#md.update(data['md'])
#cd.update(data['cd'])
#pp.pprint(btce.tick([{'primary': 'usd', 'secondary': 'btc'}, {'primary': 'btc', 'secondary': 'ltc'}]))
#pp.pprint(btce.book({'primary': 'usd', 'secondary': 'btc'}))
#pp.pprint(btce.balance())
#pp.pprint(btce.trade({'primary': 'usd', 'secondary': 'btc'}, 'sell', 999, 0.01))
#pp.pprint(btce.cancel(1387816933))
#pp.pprint(btce.order('1387816933'))
#pp.pprint(btce.active())
#pp.pprint(btce.withdraw('btc', 0.02, '185RuZiCGPCAdSaty6ZPoFSNK3ZZc62aP7'))

# re-check btce.active!
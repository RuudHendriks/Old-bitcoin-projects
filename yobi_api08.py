import pprint
import requests
import json
import time
import urllib.parse
import hmac
import hashlib
import settings1 as settings

#pp = pprint.PrettyPrinter(indent=2, width=79, compact=False)


#md = settings.md['yobi']
#cd = settings.cd['yobi']
#ed = settings.ed['yobi']
#mp = settings.mp


class yobi:

	def paircorr(pair, function, check = 'yes'):
		pair = pair.split('_')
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
					result['name'] = str(pair[1] + '_' + pair[0])
				if settings.mp[pair[0]] < settings.mp[pair[1]]:
					result['primary'] = pair[0]
					result['secondary'] = pair[1]
					result['inv'] = 0
					result['base'] = pair[1]
					result['quote'] = pair[0]
					result['name'] = str(pair[0] + '_' + pair[1])
			else:
				print('yobi paircorr none in mp')
				return 0
			return result
		if function == 'split':
			result = {'one': one, 'two': two}
			return result

	def call(method, auth = 0, params = {}):
		if auth == 0:
			url = 'https://yobit.net/api/3/' + method + '/'
			if params:
				url += params
			# add ', timeout = 10' ?
			req = requests.get(url)
			try:
				result = json.loads(req.text)
			except Exception as e:
				if req != '<Response [500]>' and req != '<Response [200]>':
					print('yobi call error')
					print(url)
					print(req)
					print(e)
				result = 0
		if auth == 1:
			url = 'https://yobit.net/tapi'
			nonce = int(time.time())
			if int(nonce) < int(time.time()):
				nonce = int(time.time())
			else:
				nonce = nonce + 1
			params.update({'method': method, 'nonce': nonce})
			body = urllib.parse.urlencode(params).encode('UTF-8')
			signature = hmac.new(settings.ed['yobi']['secret'].encode('UTF-8'), body, hashlib.sha512).hexdigest()
			headers = {'Key': settings.ed['yobi']['key'], 'Sign': signature}
			req = requests.post(url, data = params, headers = headers)
			try:
				result = json.loads(req.text)
			except Exception as e:
				print('yobi auth call error')
				print(method)
				print(req)
				print(e)
				result = 0
			req = None
		return result

	def info(md, cd):
		result = {'md': md, 'cd': cd, 'pairs': []}
		data = yobi.call('info')
		error = 0
		if data != None and data != 0:
			for key, val in data['pairs'].items():
				pair = yobi.paircorr(key, 'order')
				if pair != 0:
					if pair['primary'] not in result['md']['pairs']:
						result['md']['pairs'][pair['primary']] = {}
					if pair['secondary'] not in result['md']['pairs'][pair['primary']]:
						result['md']['pairs'][pair['primary']][pair['secondary']] = {}
					result['md']['pairs'][pair['primary']][pair['secondary']].update({'decimal_places': val['decimal_places'], 'min_rate': val['min_price'], 'max_rate': val['max_price'], 'fee': (val['fee']/100), 'min_amount': val['min_amount'], 'inv': '', 'name': key})
					if pair['primary'] not in result['md']['currencies']:
						result['md']['currencies'][pair['primary']] = {}
					result['md']['currencies'][pair['primary']].update({'name': pair['quote']})
					if pair['secondary'] not in result['md']['currencies']:
						result['md']['currencies'][pair['secondary']] = {}
					result['md']['currencies'][pair['secondary']].update({'name': pair['base']})
					if key not in result['cd']['pairs']:
						result['cd']['pairs'].update({key: {'primary': pair['primary'], 'secondary': pair['secondary']}})
					if pair['base'] not in result['cd']['currencies']:
						result['cd']['currencies'].update({pair['base']: pair['secondary']})
					if pair['quote'] not in result['cd']['currencies']:
						result['cd']['currencies'].update({pair['quote']: pair['primary']})
		else:
			print('yobi info error')
			print(data)
			result = 0
			error = 1
		data = None
		for key, val in result['cd']['pairs'].items():
			data = yobi.call('ticker', 0, result['md']['pairs'][val['primary']][val['secondary']]['name'])
			if data != None and data != 0:
				result['md']['pairs'][val['primary']][val['secondary']].update({'vol': data[result['md']['pairs'][val['primary']][val['secondary']]['name']]['vol_cur']})
			else:
				print('yobi info vol error')
				print(key)
				print(data)
				error = 1
		data = None
		for key, val in result['cd']['currencies'].items():
			if key == 'usd':
				continue
			data = yobi.call('GetDepositAddress', 1, {'coinName': result['cd']['currencies'][key]})
			if data != None and data != 0 and data['success'] == 1:
				result['md']['currencies'][result['cd']['currencies'][key]].update({'address': data['return']['address']})
			else:
				print('yobi info address error')
				print(key)
				print(data)
				error = 1
		return result, error

	def multitick(pairs):
		return yobi.tick(pairs)

	def tick(pairs):
		string = ''
		for name in pairs.keys():
			string += name + '-'
		data = yobi.call('ticker', 0, string[:-1])
		if data != 0 and data != None and 'error' not in data:
			error = 0
			now = int(time.time())
			result = {}
			for key, val in data.items():
				pair = yobi.paircorr(key, 'order')
				if pair['primary'] not in result:
					result.update({pair['primary']: {}})
				result[pair['primary']].update({pair['secondary']: {now: {'yobi': {'buy': val['buy'], 'sell': val['sell'], 'last': val['last'], 'time': val['updated']}}}})

		else:
			result = 0
			error = 1
	#		print('yobi tick error')
	#		print(data)
	#		print(pairs)
	#		print(string[:-1])
		return result, error

	def book(pair):
		global md
		data = yobi.call('depth', 0, md['pairs'][pair['primary']][pair['secondary']]['name'])
		if data != 0 and data != None and 'error' not in data:
			count = 0
			result = {'asks': {}, 'bids': {}}
			while count < 10:
				tempasks = data[[md]['pairs'][pair['primary']][pair['secondary']]['name']]['asks']
				tempbids = data[[md]['pairs'][pair['primary']][pair['secondary']]['name']]['bids']
				result['asks'].update({tempasks[count][0]: tempbids[count][1]})
				result['bids'].update({tempbids[count][0]: tempbids[count][1]})
				count += 1
		else:
			result = 0
			print('yobi book error')
			print(data)
			print(pair)
		return result

	def balance():
		data = yobi.call('getInfo', 1)
		if data != 0 and data != None and data['success'] == 1:
			result = {}
			for key, val in data['return']['funds'].items():
				result.update({key: val})
		else:
			print('yobi balance error')
			print(data)
			result = 0
		return result

	def trade(pair, order, amount, rate):
		global md
		params = {'pair': md['pairs'][pair['primary']][pair['secondary']]['name'], 'type': order, 'rate': rate, 'amount': amount}
		data = yobi.call('Trade', 1, params)
		if data['success'] == 1:
			result = data['return']['order_id']
		else:
			print('yobi trade error')
			result = 0
			print(data)
		return result

	def order(order_id):
		data = yobi.call('OrderInfo', 1, {'order_id': order_id})
		print(data)
		if data['success'] == 1:
			temp = data['return'][order_id]
			result = {'pair': temp['pair'], 'order': temp['type'], 'amount': temp['amount'], 'rate': temp['rate']}
			if temp['status'] == 0:
				result.update({'status': 'active'})
			else:
				result.update({'status': 'inactive'})
		else:
			print('yobi order error')
			result = 0
			print(data)
		return result

	def cancel(order_id):
		data = yobi.call('CancelOrder', 1, {'order_id': order_id})
		if data['success'] == 1:
			result = 1
		else:
			print('yobi cancel error')
			result = 0
			print(data)
		return result

	def withdraw(currency, amount, address):
		data = yobi.call('WithdrawCoinsToAddress', 1, {'coinName': currency, 'amount': amount, 'address': address})
		print(data)
		if data['success'] == 1:
			result = 1
		else:
			print('yobi withdraw error')
			result = 0
			print(data)
		return result

	def active():
		result = {}
		for pair in cd['pairs']:
			data = yobi.call('ActiveOrders', 1, {'pair': pair})
			if data['success'] == 1 and 'return' in data:
				for key, val in data['return'].items():
					result.update({key: {'pair': val['pair'], 'rate': val['rate'], 'amount': val['amount'], 'order': val['type']}})
					if val['status'] == 0:
						result[key].update({'status': 'active'})
					else:
						result[key].update({'status': 'inactive'})
		return result



#info = yobi.info()
#md['yobi'].update(info['md'])
#cd['yobi'].update(info['cd'])
#pp.pprint(md)
#pp.pprint(cd)
#pp.pprint(yobi.tick([{'primary': 'btc', 'secondary': 'ltc'}, {'primary': 'btc', 'secondary': 'eth'}]))
#pp.pprint(yobi.book({'primary': 'btc', 'secondary': 'ltc'}))
#pp.pprint(yobi.balance())
#pp.pprint(yobi.trade({'primary': 'btc', 'secondary': 'ltc'}, 'buy', 0.1, 0.003))
#pp.pprint(yobi.order('10000179699414'))
#pp.pprint(yobi.active()) 
#pp.pprint(yobi.cancel('10000179699414'))
#pp.pprint(yobi.withdraw())

#requires manual fee update from wallet withdrawal page

# updates: give all necessities of a funtion in it's parameters, instead of taking it from the global namespace!
import csv
import json
import os
import sys
import urllib.parse
import urllib.request

BASE = 'https://api.etsy.com/v3/application/'
HEADERS = {'x-api-key': os.environ['ETSY_KEY'] + ':' + os.environ['ETSY_SECRET']}

def get(path, params=None):
    url = BASE + path + ('?' + urllib.parse.urlencode(params) if params else '')
    with urllib.request.urlopen(urllib.request.Request(url, headers=HEADERS), timeout=30) as response:
        return json.load(response)

def money(value):
    if not value or value.get('currency_code') != 'USD' or not value.get('divisor'):
        raise ValueError('Missing USD buyer price')
    return f"{value['amount'] / value['divisor']:.2f} USD"

def main():
    with open('listing_ids.json', encoding='utf-8') as f:
        ids_to_update = json.load(f)
    if not ids_to_update:
        raise ValueError('No configured listings; refusing empty feed')
    rows = []
    for start in range(0, len(ids_to_update), 100):
        ids = ','.join(str(x) for x in ids_to_update[start:start+100])
        data = get('listings/batch', {'listing_ids': ids, 'includes': 'Images,BuyerPrice', 'buyer_country': 'US', 'currency': 'USD'})
        if len(data['results']) != len(ids.split(',')):
            raise ValueError('Incomplete batch response')
        for item in data['results']:
            if item['state'] != 'active':
                raise ValueError('A listing is no longer active; refusing stale feed')
            bp = item.get('buyer_price')
            if not bp:
                raise ValueError('Buyer price unavailable')
            price = bp.get('discounted_price') if bp.get('has_discount') else bp.get('original_price')
            images = item.get('images') or []
            if not images or not images[0].get('url_fullxfull'):
                raise ValueError('Listing image unavailable')
            rows.append({'id': item['listing_id'], 'title': item['title'], 'description': item['description'], 'availability':'in stock', 'condition':'new', 'price':money(price), 'link':item['url'], 'image_link':images[0]['url_fullxfull'], 'brand':'Rose Medium Tarot'})
    path = sys.argv[1] if len(sys.argv) > 1 else 'feed.csv'
    with open(path, 'w', encoding='utf-8', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=['id','title','description','availability','condition','price','link','image_link','brand'])
        writer.writeheader()
        writer.writerows(rows)
    print(f'Created feed with {len(rows)} listings')

if __name__ == '__main__':
    main()


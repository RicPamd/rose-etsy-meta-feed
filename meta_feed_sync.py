import csv
import html
import json
import os
import sys
import urllib.parse
import urllib.request
from datetime import datetime, timezone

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

def product_type(title):
    title = title.lower()
    if 'career' in title and not any(word in title for word in ('love', 'life', 'future', 'truth', 'question', '2027')):
        return 'Psychic & Tarot Readings > Career Readings'
    if any(word in title for word in ('relationship', 'love', 'telepathy')) and not any(word in title for word in ('career', 'future predictions')):
        return 'Psychic & Tarot Readings > Love & Relationship Readings'
    if 'birthday' in title:
        return 'Psychic & Tarot Readings > Birthday Readings'
    if 'blind' in title:
        return 'Psychic & Tarot Readings > Blind Readings'
    if any(word in title for word in ('2027', '12 month', '12 future')):
        return 'Psychic & Tarot Readings > Future Readings'
    return 'Psychic & Tarot Readings > Personal Readings'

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
            images = item.get('images') or []
            if not images or not images[0].get('url_fullxfull'):
                raise ValueError('Listing image unavailable')
            images.sort(key=lambda image: image.get('rank', 999))
            extra_images = ','.join(image['url_fullxfull'] for image in images[1:21] if image.get('url_fullxfull'))
            if len(extra_images) > 2000:
                raise ValueError('Additional image URLs exceed Meta limit')
            original = money(bp.get('original_price'))
            sale = money(bp.get('discounted_price')) if bp.get('has_discount') else ''
            start, end = bp.get('discount_start_epoch'), bp.get('discount_end_epoch')
            def utc(epoch):
                return datetime.fromtimestamp(epoch, timezone.utc).strftime('%Y-%m-%dT%H:%M%z')
            effective = f'{utc(start)}/{utc(end)}' if sale and start and end else ''
            rows.append({'id': item['listing_id'], 'title': html.unescape(item['title']), 'description': html.unescape(item['description']), 'product_type':product_type(item['title']), 'availability':'in stock', 'condition':'new', 'price':original, 'sale_price':sale, 'sale_price_effective_date':effective, 'link':item['url'], 'image_link':images[0]['url_fullxfull'], 'additional_image_link':extra_images, 'brand':'Rose Medium Tarot'})
    path = sys.argv[1] if len(sys.argv) > 1 else 'feed.csv'
    with open(path, 'w', encoding='utf-8', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=['id','title','description','product_type','availability','condition','price','sale_price','sale_price_effective_date','link','image_link','additional_image_link','brand'])
        writer.writeheader()
        writer.writerows(rows)
    print(f'Created feed with {len(rows)} listings')

if __name__ == '__main__':
    main()


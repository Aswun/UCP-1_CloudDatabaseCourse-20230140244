import requests
from bs4 import BeautifulSoup
from pymongo import MongoClient
import random
import time

# MongoDB connection (Pastikan untuk merahasiakan username & password ini jika di-upload ke publik)
client = MongoClient(
    'mongodb+srv://AswinLP:1234ag56@amp.jrem03c.mongodb.net/?retryWrites=true&w=majority&appName=kikidulopeme')

def crawl_cnbc_sustainability():
    # Menggunakan Tag 'sustainability' karena halaman pencarian CNBC bersifat dinamis (JS-loaded)
    # yang menyebabkan BeautifulSoup tidak bisa menemukan artikel.
    base_url = 'https://www.cnbcindonesia.com/tag/sustainability'
    
    # Membuat/menggunakan collection baru
    collections = client['scheduler_auto']['CNBC_Sustainability']

    max_page = 10
    page = 1

    # Menggunakan User-Agent agar tidak mudah diblokir
    headers = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
    }

    while page <= max_page:
        # Tag CNBC menggunakan parameter 'page' untuk pagination
        url = f'{base_url}?page={page}'
        print(f'📄 Crawling halaman {page} -> {url}')

        try:
            res = requests.get(url, headers=headers)
            soup = BeautifulSoup(res.text, 'lxml')

            # Mencari tag article list di halaman pencarian CNBC
            articles = soup.find_all('article')
            if not articles:
                # Fallback ke tag list <li> jika struktur <article> tidak ditemukan
                articles = [li for li in soup.find_all('li') if li.find('a') and 'berita' in li.find('a').get('href', '')]

            if not articles:
                print('❌ Tidak ada lagi artikel di halaman ini, proses crawling selesai.')
                break

            for artikel in articles:
                try:
                    link_tag = artikel.find('a')
                    link = link_tag['href'] if link_tag else None
                    
                    if not link or 'cnbcindonesia.com' not in link:
                        continue

                    # Menghindari crawling ulang data yang sudah ada (mencegah duplikasi)
                    if collections.find_one({'url': link}):
                        print(f'🚨 Artikel sudah ada di Database, skip ke selanjutnya...')
                        continue

                    # Masuk ke halaman detail artikel
                    isi_res = requests.get(link, headers=headers)
                    isi_soup = BeautifulSoup(isi_res.text, 'lxml')

                    # 1. Judul
                    judul_meta = isi_soup.find('meta', attrs={'property': 'og:title'})
                    judul_tag = isi_soup.find('h1')
                    judul = judul_meta['content'].strip() if judul_meta else (judul_tag.text.strip() if judul_tag else None)

                    if not judul: continue

                    # 2. Tanggal Publish
                    tanggal_meta = isi_soup.find('meta', attrs={'name': 'dtk:publishdate'}) or isi_soup.find('meta', attrs={'property': 'article:published_time'})
                    tanggal = tanggal_meta['content'].strip() if tanggal_meta else 'tanggal tidak ditemukan'

                    # 3. Author
                    author_meta = isi_soup.find('meta', attrs={'name': 'dtk:author'}) or isi_soup.find('meta', attrs={'name': 'author'})
                    author = author_meta['content'].strip() if author_meta else 'author tidak ditemukan'

                    # 4. Tag / Kategori
                    tags_meta = isi_soup.find('meta', attrs={'name': 'keywords'})
                    tags = tags_meta['content'].strip() if tags_meta else 'tags tidak ditemukan'

                    # 5. Isi Berita (CNBC menggunakan div dengan class detail_text)
                    body_content = isi_soup.find('div', class_='detail_text') or isi_soup.find('div', class_='detail-text')
                    if body_content:
                        isi_paragraf_list = [p.get_text(strip=True) for p in body_content.find_all('p') if p.get_text(strip=True)]
                        isi_berita = ' '.join(isi_paragraf_list) if isi_paragraf_list else 'isi tidak ditemukan'
                    else:
                        isi_berita = 'isi tidak ditemukan'

                    # 6. Thumbnail
                    thumbnail_meta = isi_soup.find('meta', attrs={'property': 'og:image'})
                    thumbnail_url = thumbnail_meta['content'].strip() if thumbnail_meta else 'thumbnail tidak ditemukan'

                    # Insert data
                    collections.insert_one({
                        'url': link,
                        'judul': judul,
                        'tanggal_publish': tanggal,
                        'author': author,
                        'tag_kategori': tags,
                        'isi_berita': isi_berita,
                        'thumbnail': thumbnail_url,
                    })
                    print(f'✅ Tersimpan: {judul[:50]}...')

                    # Jeda waktu agar server tujuan tidak menganggapnya sebagai serangan DDoS
                    time.sleep(random.uniform(0.5, 1.5))

                except Exception as e:
                    print(f'❌ Error saat memproses artikel {link}: {e}')

        except Exception as e:
             print(f'❌ Error mengambil halaman {page}: {e}')

        page += 1

if __name__ == '__main__':
    print("🚀 Mulai crawling data CNBC Indonesia...")
    crawl_cnbc_sustainability()
    print("Selesai!")
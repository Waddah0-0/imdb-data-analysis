import requests
from bs4 import BeautifulSoup
import pandas as pd
import re
import json
from concurrent.futures import ThreadPoolExecutor, as_completed

headers = {'User-Agent': 'Mozilla/5.0'}

def get_director(url):
    try:
        r = requests.get(url, headers=headers, timeout=3)
        soup = BeautifulSoup(r.content, 'html.parser')
        links = soup.find_all('a', href=re.compile(r'/name/nm'))
        directors = []
        for link in links[:10]:
            parent = link.find_parent()
            if parent and ('director' in parent.text.lower() or 'creator' in parent.text.lower()):
                directors.append(link.text.strip())
        return ', '.join(directors[:3]) if directors else ', '.join([l.text.strip() for l in links[:3]])
    except:
        return ''

all_movies = []

for page in range(1, 100):
    url = f"https://www.imdb.com/search/title/?title_type=feature,tv_series&count=100&start={(page-1)*100+1}"
    r = requests.get(url, headers=headers)
    soup = BeautifulSoup(r.content, 'html.parser')
    
    # Get genre from JSON
    json_movies = []
    for script in soup.find_all('script'):
        if script.string and 'titleListItems' in script.string:
            try:
                text = script.string
                data = json.loads(text[text.find('{"props"'):text.rfind('}')+1])
                json_movies = data.get('props', {}).get('pageProps', {}).get('searchResults', {}).get('titleResults', {}).get('titleListItems', [])
                break
            except:
                pass
    
    items = soup.find_all('li', class_='ipc-metadata-list-summary-item')
    page_movies = []
    urls = []
    
    for idx, item in enumerate(items):
        title = item.find('h3', class_='ipc-title__text').text.strip().split('. ', 1)[-1] if item.find('h3', class_='ipc-title__text') else ''
        date = item.find_all('span', class_='dli-title-metadata-item')[0].text.strip() if item.find_all('span', class_='dli-title-metadata-item') else ''
        runtime = next((s.text.strip() for s in item.find_all('span', class_='dli-title-metadata-item') if 'h' in s.text or 'm' in s.text), '')
        genre = ', '.join([g.get('genre', g) if isinstance(g, dict) else str(g) for g in json_movies[idx].get('genres', [])]) if idx < len(json_movies) else ''
        rating = item.find('span', class_='ipc-rating-star--rating').text.strip() if item.find('span', class_='ipc-rating-star--rating') else ''
        score = item.find('span', class_='metacritic-score-box').text.strip() if item.find('span', class_='metacritic-score-box') else ''
        description = item.find('div', class_='ipc-html-content-inner-div').text.strip() if item.find('div', class_='ipc-html-content-inner-div') else ''
        votes = item.find('span', class_='ipc-rating-star--voteCount').text.strip() if item.find('span', class_='ipc-rating-star--voteCount') else ''
        
        link = item.find('a', class_='ipc-title-link-wrapper')
        movie_url = 'https://www.imdb.com' + link['href'] if link and link.get('href') else ''
        urls.append(movie_url)
        
        page_movies.append({
            "Title": title, "Date": date, "Runtime": runtime, "Genre": genre,
            "Rating": rating, "Score": score, "Description": description, "Votes": votes
        })
    
    # Get directors in parallel
    directors = [''] * len(urls)
    with ThreadPoolExecutor(max_workers=10) as executor:
        futures = {executor.submit(get_director, url): i for i, url in enumerate(urls) if url}
        for future in as_completed(futures):
            directors[futures[future]] = future.result()
    
    for i, movie in enumerate(page_movies):
        movie['Director'] = directors[i]
        all_movies.append(movie)
    
    print(f"Page {page} done")

df = pd.DataFrame(all_movies)
df.to_csv('imdb_movies.csv', index=False)
df

import httpx
from urllib.parse import quote

API = "https://ru.wikipedia.org/w/api.php"
HEADERS = {"User-Agent": "QuizForgeStudentProject/1.0 (educational demo)"}

async def search_topics(query: str):
    params = {"action":"query","list":"search","srsearch":query,"srlimit":8,
              "format":"json","utf8":1}
    async with httpx.AsyncClient(timeout=15, headers=HEADERS) as client:
        r = await client.get(API, params=params)
        r.raise_for_status()
        data = r.json()
    return [{"title": x["title"], "url": "https://ru.wikipedia.org/wiki/" + quote(x["title"].replace(" ", "_"))}
            for x in data.get("query", {}).get("search", [])]

async def article_summary(title: str):
    url = "https://ru.wikipedia.org/api/rest_v1/page/summary/" + quote(title.replace(" ", "_"))
    async with httpx.AsyncClient(timeout=15, headers=HEADERS) as client:
        r = await client.get(url)
        r.raise_for_status()
        d = r.json()
    return {"title": d.get("title", title), "summary": d.get("extract", ""),
            "url": d.get("content_urls", {}).get("desktop", {}).get("page",
                    "https://ru.wikipedia.org/wiki/" + quote(title.replace(" ", "_")))}

async def pageviews(title: str):
    slug = quote(title.replace(" ", "_"), safe="")
    end = date.today() - timedelta(days=1)
    start = end - timedelta(days=29)
    url = (f"https://wikimedia.org/api/rest_v1/metrics/pageviews/per-article/"
           f"ru.wikipedia/all-access/user/{slug}/daily/{start:%Y%m%d}00/{end:%Y%m%d}00")
    async with httpx.AsyncClient(timeout=15, headers=HEADERS) as client:
        r = await client.get(url)
        r.raise_for_status()
        return sum(x.get("views", 0) for x in r.json().get("items", []))

async def commons_image(query: str):
    params = {"action":"query","generator":"search","gsrsearch":f"filetype:bitmap {query}",
              "gsrnamespace":6,"gsrlimit":1,"prop":"imageinfo","iiprop":"url|extmetadata",
              "iiurlwidth":900,"format":"json"}
    async with httpx.AsyncClient(timeout=15, headers=HEADERS) as client:
        r = await client.get("https://commons.wikimedia.org/w/api.php", params=params)
        r.raise_for_status()
        pages = r.json().get("query", {}).get("pages", {})
    if not pages:
        return None
    p = next(iter(pages.values()))
    info = p.get("imageinfo", [{}])[0]
    meta = info.get("extmetadata", {})
    license_name = meta.get("LicenseShortName", {}).get("value", "Проверьте лицензию на странице файла")
    return {"title": p.get("title", "Файл Wikimedia Commons"),
            "image_url": info.get("thumburl", info.get("url")),
            "page_url": info.get("descriptionurl", ""),
            "license": license_name}

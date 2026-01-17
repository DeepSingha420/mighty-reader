
import flet as ft
import requests
from bs4 import BeautifulSoup
import zipfile
import threading
import os

# --- LOGIC: THE SCRAPER ---
class BookScraper:
    def get_ebangla_catalog(self, page=1):
        url = f"https://www.ebanglalibrary.com/books/page/{page}/"
        try:
            headers = {'User-Agent': 'Mozilla/5.0'}
            response = requests.get(url, headers=headers)
            soup = BeautifulSoup(response.content, 'html.parser')
            books = []
            for article in soup.select('article'):
                title_tag = article.select_one('h2.entry-title a')
                img_tag = article.select_one('img')
                if title_tag:
                    books.append({
                        'title': title_tag.get_text(strip=True),
                        'url': title_tag['href'],
                        'cover': img_tag['src'] if img_tag else "https://via.placeholder.com/150",
                        'source': 'eBangla'
                    })
            return books
        except Exception as e:
            print(e)
            return []

    def download_epub(self, book_url, title):
        headers = {'User-Agent': 'Mozilla/5.0'}
        response = requests.get(book_url, headers=headers)
        soup = BeautifulSoup(response.content, 'html.parser')
        
        links = soup.select('.entry-content a')
        chapters = []
        for link in links:
             if 'ebanglalibrary.com' in link.get('href', ''):
                 chapters.append((link.get_text(strip=True), link['href']))
        
        filename = f"{title[:20].replace(' ', '_')}.epub"
        
        # Simple text aggregation for the reader
        full_text = f"# {title}\n\n"
        
        for i, (chap_title, chap_url) in enumerate(chapters):
            c_resp = requests.get(chap_url, headers=headers)
            c_soup = BeautifulSoup(c_resp.content, 'html.parser')
            text_div = c_soup.select_one('.entry-content')
            
            if text_div:
                # Remove junk
                for junk in text_div(['script', 'style', 'div']): junk.decompose()
                # Get text
                text_content = text_div.get_text(separator='\n').strip()
                full_text += f"## {chap_title}\n\n{text_content}\n\n***\n\n"
        
        # Save as Markdown (Flet reads Markdown beautifully)
        with open(filename + ".md", "w", encoding="utf-8") as f:
            f.write(full_text)
            
        return filename + ".md"

# --- UI: THE APP ---
def main(page: ft.Page):
    page.title = "Universal Reader"
    page.theme_mode = ft.ThemeMode.LIGHT
    page.padding = 10
    
    scraper = BookScraper()
    
    # -- COMPONENTS --
    
    # 1. Loading Ring
    loader = ft.ProgressBar(width=400, color="teal", visible=False)
    
    # 2. Book Grid
    books_grid = ft.GridView(
        expand=1,
        runs_count=5,
        max_extent=150,
        child_aspect_ratio=0.7,
        spacing=10,
        run_spacing=10,
    )
    
    # 3. Reader View
    reader_markdown = ft.Markdown(
        selectable=True,
        extension_set=ft.MarkdownExtensionSet.GITHUB_WEB
    )
    reader_view = ft.Column([reader_markdown], scroll=ft.ScrollMode.ALWAYS, expand=True)

    # -- EVENTS --
    
    def open_reader(filename):
        with open(filename, 'r', encoding='utf-8') as f:
            content = f.read()
        reader_markdown.value = content
        page.go("/reader")
    
    def download_book(e, book):
        loader.visible = True
        page.update()
        
        def _thread_target():
            fname = scraper.download_epub(book['url'], book['title'])
            loader.visible = False
            page.update()
            open_reader(fname)
            
        threading.Thread(target=_thread_target).start()

    def load_catalog(e=None):
        books_grid.controls.clear()
        loader.visible = True
        page.update()
        
        def _thread_target():
            books = scraper.get_ebangla_catalog(1)
            for book in books:
                # Create Card
                c = ft.Card(
                    content=ft.Container(
                        content=ft.Column([
                            ft.Image(src=book['cover'], height=120, fit=ft.ImageFit.COVER),
                            ft.Text(book['title'], size=12, weight="bold", no_wrap=True, overflow=ft.TextOverflow.ELLIPSIS),
                            ft.Text("eBangla", size=10, color="grey")
                        ], spacing=5),
                        padding=10,
                        on_click=lambda e, b=book: download_book(e, b)
                    )
                )
                books_grid.controls.append(c)
            
            loader.visible = False
            page.update()
            
        threading.Thread(target=_thread_target).start()

    # -- NAVIGATION --
    
    def route_change(route):
        page.views.clear()
        
        # Home View
        page.views.append(
            ft.View(
                "/",
                [
                    ft.AppBar(title=ft.Text("Library"), bgcolor=ft.colors.TEAL),
                    loader,
                    books_grid
                ]
            )
        )
        
        # Reader View
        if page.route == "/reader":
            page.views.append(
                ft.View(
                    "/reader",
                    [
                        ft.AppBar(title=ft.Text("Reader"), bgcolor=ft.colors.TEAL),
                        reader_view
                    ]
                )
            )
        page.update()

    def view_pop(view):
        page.views.pop()
        top_view = page.views[-1]
        page.go(top_view.route)

    page.on_route_change = route_change
    page.on_view_pop = view_pop
    
    # Start
    page.go(page.route)
    load_catalog()

ft.app(target=main)

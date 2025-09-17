from flask import Flask, render_template, request, send_file, session, redirect, url_for
import requests
from bs4 import BeautifulSoup
import csv
import os
from datetime import datetime
import random
import time
import pandas as pd

app = Flask(__name__)
app.secret_key = 'amazon-comparator-secret-key-2024'
app.config['PERMANENT_SESSION_LIFETIME'] = 3600

USER_AGENTS = [
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/90.0.4430.93 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/92.0.4515.107 Safari/537.36",
]

if not os.path.exists('data'):
    os.makedirs('data')

def initialize_data_files():
    if not os.path.exists('data/operators.csv'):
        with open('data/operators.csv', 'w', newline='', encoding='utf-8') as f:
            writer = csv.writer(f)
            writer.writerow(['email', 'category', 'subcategory', 'status'])
            writer.writerow(['operator1@company.com', 'Electronics', 'Smartphones', 'active'])
            writer.writerow(['operator2@company.com', 'Electronics', 'Laptops', 'active'])
    
    if not os.path.exists('data/categories.csv'):
        with open('data/categories.csv', 'w', newline='', encoding='utf-8') as f:
            writer = csv.writer(f)
            writer.writerow(['category', 'subcategory'])
            default_categories = [
                ['Electronics', 'Smartphones'],
                ['Electronics', 'Laptops'],
                ['Electronics', 'Headphones'],
                ['Home & Kitchen', 'Appliances'],
                ['Home & Kitchen', 'Furniture'],
                ['Books', 'Fiction'],
                ['Books', 'Non-Fiction']
            ]
            writer.writerows(default_categories)

initialize_data_files()

def get_headers():
    return {
        "User-Agent": random.choice(USER_AGENTS),
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8",
        "Accept-Language": "en-US,en;q=0.5",
        "Connection": "keep-alive",
    }

def scrape_product(url):
    product = {
        "title": "Not found",
        "price": "Not found",
        "rating": "Not found",
        "description": "Not found",
        "details": "Not found",
        "image": "",
        "url": url
    }
    
    try:
        time.sleep(1)
        response = requests.get(url, headers=get_headers(), timeout=15)
        response.raise_for_status()
        soup = BeautifulSoup(response.content, "html.parser")

        title = soup.find("span", {"id": "productTitle"})
        product["title"] = title.get_text(strip=True) if title else "Not found"

        price = soup.find("span", {"class": "a-price-whole"})
        if price:
            product["price"] = price.get_text(strip=True)
        else:
            price = soup.find("span", {"class": "a-offscreen"})
            product["price"] = price.get_text(strip=True) if price else "Not found"
        
        rating = soup.find("span", {"class": "a-icon-alt"})
        product["rating"] = rating.get_text(strip=True) if rating else "Not found"

        description = soup.find("div", {"id": "feature-bullets"})
        if description:
            desc_text = description.get_text(strip=True)
            if len(desc_text) > 500:
                desc_text = desc_text[:500] + "..."
            product["description"] = desc_text

        img = soup.find("img", {"id": "landingImage"})
        if img and img.get("src"):
            product["image"] = img["src"]

    except Exception as e:
        product["title"] = f"Error: {str(e)}"
    
    return product

def save_to_csv(data, filename=None):
    if filename is None:
        filename = f"data/product_comparisons_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
   
    file_exists = os.path.isfile(filename)
    
    with open(filename, 'a', newline='', encoding='utf-8') as csvfile:
        fieldnames = ['timestamp', 'operator_email', 'category', 'subcategory', 'product_type', 
                     'status', 'title', 'price', 'rating', 'description', 'details', 'image', 'url']
        writer = csv.DictWriter(csvfile, fieldnames=fieldnames)

        if not file_exists:
            writer.writeheader()

        for product in data:
            product_data = {
                'timestamp': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
                'operator_email': session.get('operator_email', ''),
                'category': session.get('category', ''),
                'subcategory': session.get('subcategory', ''),
                'product_type': product.get('product_type', ''),
                'status': product.get('status', ''),
                'title': product.get('title', ''),
                'price': product.get('price', ''),
                'rating': product.get('rating', ''),
                'description': product.get('description', ''),
                'details': product.get('details', ''),
                'image': product.get('image', ''),
                'url': product.get('url', '')
            }
            writer.writerow(product_data)
    
    return filename

def get_operators():
    try:
        df = pd.read_csv('data/operators.csv')
        return df.to_dict('records')
    except:
        return []

def get_categories():
    try:
        df = pd.read_csv('data/categories.csv')
        return df.to_dict('records')
    except:
        return []

def add_operator(email, category, subcategory):
    operators = get_operators()
    operators.append({
        'email': email,
        'category': category,
        'subcategory': subcategory,
        'status': 'active'
    })
    df = pd.DataFrame(operators)
    df.to_csv('data/operators.csv', index=False)

@app.route('/')
def home():
    if session.get('is_admin'):
        return redirect(url_for('admin_dashboard'))
    elif session.get('operator_email'):
        return redirect(url_for('operator_interface'))
    return redirect(url_for('login'))

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form.get('email')
        password = request.form.get('password')
        
        if email == 'admin@amazoncomparator.com' and password == 'admin123':
            session['is_admin'] = True
            return redirect(url_for('admin_dashboard'))
        
        operators = get_operators()
        operator = next((op for op in operators if op['email'] == email and op['status'] == 'active'), None)
        if operator:
            session['operator_email'] = email
            session['category'] = operator['category']
            session['subcategory'] = operator['subcategory']
            return redirect(url_for('operator_interface'))
        
        return render_template('login.html', error='Invalid credentials')
    
    return render_template('login.html')

@app.route('/admin')
def admin_dashboard():
    if not session.get('is_admin'):
        return redirect(url_for('login'))
    
    operators = get_operators()
    categories = get_categories()
    
    return render_template('admin.html', operators=operators, categories=categories)

@app.route('/admin/add-operator', methods=['POST'])
def add_operator_route():
    if not session.get('is_admin'):
        return redirect(url_for('login'))
    
    email = request.form.get('email')
    category = request.form.get('category')
    subcategory = request.form.get('subcategory')
    
    add_operator(email, category, subcategory)
    return redirect(url_for('admin_dashboard'))

@app.route('/operator')
def operator_interface():
    if not session.get('operator_email'):
        return redirect(url_for('login'))
    
    return render_template('operator.html')

@app.route('/operator/compare', methods=['POST'])
def operator_compare():
    if not session.get('operator_email'):
        return redirect(url_for('login'))
    
    products = []
    new_product_mode = False
    
    if 'edited_title_2' in request.form:
        products = [{
            "title": request.form.get('original_title_1', ''),
            "price": request.form.get('original_price_1', ''),
            "rating": request.form.get('original_rating_1', ''),
            "description": request.form.get('original_description_1', ''),
            "details": request.form.get('original_details_1', ''),
            "image": request.form.get('original_image_1', ''),
            "url": request.form.get('original_url_1', ''),
            "status": "Accepted",
            "product_type": "Product 1"
        }, {
            "title": request.form.get('edited_title_2', ''),
            "price": request.form.get('edited_price_2', ''),
            "rating": request.form.get('edited_rating_2', ''),
            "description": request.form.get('edited_description_2', ''),
            "details": request.form.get('edited_details_2', ''),
            "image": request.form.get('original_image_2', ''),
            "url": request.form.get('original_url_2', ''),
            "status": "Edited",
            "product_type": "Product 2"
        }]
        save_to_csv(products)
        return render_template('operator.html', success=True, products=[])

    elif 'accept' in request.form:
        product1 = {
            "title": request.form.get('original_title_1', ''),
            "price": request.form.get('original_price_1', ''),
            "rating": request.form.get('original_rating_1', ''),
            "description": request.form.get('original_description_1', ''),
            "details": request.form.get('original_details_1', ''),
            "image": request.form.get('original_image_1', ''),
            "url": request.form.get('original_url_1', ''),
            "status": "Accepted",
            "product_type": "Product 1"
        }
        product2 = {
            "title": request.form.get('original_title_2', ''),
            "price": request.form.get('original_price_2', ''),
            "rating": request.form.get('original_rating_2', ''),
            "description": request.form.get('original_description_2', ''),
            "details": request.form.get('original_details_2', ''),
            "image": request.form.get('original_image_2', ''),
            "url": request.form.get('original_url_2', ''),
            "status": "Accepted",
            "product_type": "Product 2"
        }
        save_to_csv([product1, product2])
        return render_template('operator.html', success=True, products=[])

    elif 'new_product' in request.form and request.form['new_product'] == 'true':
        url1 = request.form.get('url1', '')
        if url1:
            product = scrape_product(url1)
            product['product_type'] = "Product 1"
            products.append(product)
            empty_product = {
                "title": "", "price": "", "rating": "", "description": "",
                "details": "", "image": "", "url": "", "product_type": "Product 2"
            }
            products.append(empty_product)
            new_product_mode = True
    else:
        url1 = request.form.get('url1', '')
        url2 = request.form.get('url2', '')
        if url1 and url2:
            for i, url in enumerate([url1, url2]):
                product = scrape_product(url)
                product['product_type'] = f"Product {i+1}"
                products.append(product)
        elif url1:
            product = scrape_product(url1)
            product['product_type'] = "Product 1"
            products.append(product)
            empty_product = {
                "title": "", "price": "", "rating": "", "description": "",
                "details": "", "image": "", "url": "", "product_type": "Product 2"
            }
            products.append(empty_product)
            new_product_mode = True
    
    return render_template('operator.html', products=products, new_product_mode=new_product_mode)

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('login'))

@app.route('/download-csv')
def download_csv():
    if not session.get('is_admin') and not session.get('operator_email'):
        return redirect(url_for('login'))
    
    csv_files = [f for f in os.listdir('data') if f.startswith('product_comparisons_') and f.endswith('.csv')]
    if not csv_files:
        return "No CSV files available"
    
    latest_file = max(csv_files, key=lambda x: os.path.getctime(os.path.join('data', x)))
    return send_file(os.path.join('data', latest_file), as_attachment=True)

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True)

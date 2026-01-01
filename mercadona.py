# Importamos librerías para manejar solicitudes HTTP y analizar HTML
import requests
from requests.exceptions import RequestException
from bs4 import BeautifulSoup
import json
import pandas as pd

# Definimos la URL base de Mercadona
BASE_URL = "https://tienda.mercadona.es"
CATEGORIES_URL = BASE_URL + "/api/categories/"
PRODUCTS_URL = BASE_URL + "/api/products/"
with open("setup.json", "r") as file:
    config = json.load(file)

if config["postals"]["mercadona"] == "":
    POSTAL_CODE = input("Código postal de Mercadona: ")
    # Escribe el código postal en el archivo de configuración
    with open("setup.json", "r+") as file:
        config = json.load(file)
        config["postals"]["mercadona"] = POSTAL_CODE
        file.seek(0)
        json.dump(config, file, indent=4)
        file.truncate()

else:
    POSTAL_CODE = config["postals"]["mercadona"] # Código postal por defecto
    

# Función para obtener una página 
def get_page(url: str, postalCode: str = POSTAL_CODE, categoryID: str = None, productID: str = None) -> str:
    """
    This function fetches a web page and returns its content in a structured JSON format.
    
    Args:
        url (str): The URL of the web page to fetch.
        postalCode (str): Postal code for location-specific content.
        categoryID (str, optional): Category ID for filtering. Defaults to None.
        productID (str, optional): Product ID for filtering. Defaults to None.

    Returns:
        str: A JSON string containing the page content or error information.
    """

    if categoryID:
        url += f"/api/categories/{categoryID}/"
    elif productID:
        url += f"/api/products/{productID}/"
    else:
        url += f"/api/categories/"
    resultado = {
        "url": url + f"?lang=es&wh=3544&postal_code={postalCode}",
        "status": None,
        "content": "",
        "error": None
    }
    print("Fetching URL:", resultado["url"])
    try:
        response = requests.get(url, timeout=10)
        response.raise_for_status()
        
        resultado["status"] = response.status_code
        
        # Intentamos convertir la respuesta a un objeto Python (dict/list)
        try:
            resultado["content"] = response.json()
        except ValueError:
            # Si la web no devolvió JSON (ej. devolvió HTML), guardamos el texto plano
            resultado["content"] = response.text
        
    except RequestException as e:
        resultado["status"] = getattr(e.response, 'status_code', None)
        resultado["error"] = str(e)

    # Ahora, al hacer dumps, si 'content' es un diccionario, se formateará bonito sin barras invertidas.
    return json.dumps(resultado["content"], indent=4, ensure_ascii=False)

# Ejemplo de uso:
# print(get_page("https://www.google.com"))


categories_list = json.loads(get_page(BASE_URL))


# Mapear el JSON a un diccionario personalizado
# Formato: {id_categoria_principal: {'name': nombre, 'subcategories': {id_sub: nombre_sub, ...}}}
custom_categories = {}
for category in categories_list['results']:
    subcategories = {sub['id']: sub['name'] for sub in category['categories']}
    custom_categories[category['id']] = {
        'name': category['name'],
        'subcategories': subcategories
    }

# Obtener productos para cada subcategoría
for main_id, main_data in custom_categories.items():

    for sub_id in list(main_data['subcategories'].keys()):
        sub_name = main_data['subcategories'][sub_id]
        
        # Fetch subcategory data
        sub_data = json.loads(get_page(BASE_URL, categoryID=str(sub_id)))
        products = []
        # Primero obtenemos la lista de categorías
        categories = sub_data.get('categories', [])

        # Recorremos cada categoría y añadimos sus productos a la lista principal
        for category in categories:
            cat_name = category.get('name', 'Unknown')
            for product in category.get('products', []):
                products.append(product)
        
        product_list = [
            {
                'id': p['id'],
                'name': p['display_name'],
                'price': p.get('price_instructions', {}).get('unit_price', 'N/A'),
                'category': main_data['name'],
                'subcategory': sub_name
            }
            for p in products
        ]

        # Update the subcategories dict
        main_data['subcategories'][sub_id] = {
            'name': sub_name,
            'products': product_list
        }

print("\nDiccionario personalizado completo con productos:")
print(custom_categories)

# Guardar el resultado en un archivo JSON
with open("results/mercadona_products.json", "w", encoding="utf-8") as f:
    json.dump(custom_categories, f, indent=4, ensure_ascii=False)


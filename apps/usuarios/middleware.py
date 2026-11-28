# Middleware para evitar que el navegador guarde páginas en caché


class NoCacheMiddleware:
    # Función para inicializar el middleware
    def __init__(self, get_response):
        self.get_response = get_response

    # Función para agregar cabeceras sin caché a las respuestas HTML
    def __call__(self, request):
        response = self.get_response(request)
        content_type = response.get('Content-Type', '')
        if 'text/html' in content_type:
            response['Cache-Control'] = 'no-store, no-cache, must-revalidate, max-age=0'
            response['Pragma'] = 'no-cache'
            response['Expires'] = '0'
        return response

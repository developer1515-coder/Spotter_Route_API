from rest_framework.decorators import api_view
from rest_framework.response import Response
from .serializers import RouteRequestSerializer
from .utils.fuel_route import process_multiple_routes

@api_view(["GET"])
def get_route(request):
    serializer = RouteRequestSerializer(data=request.GET)
    if not serializer.is_valid():
        return Response({
            "data": {},
            "status": 400,
            "message": serializer.errors,
            "error": True
        }, status=400)

    validated_data = serializer.validated_data
    start_coords = validated_data['start_coords']
    end_coords = validated_data['end_coords']

    try:
        routes_results = process_multiple_routes(start_coords=start_coords, end_coords=end_coords)
        if not routes_results:
            return Response({
                "data": {},
                "status": 404,
                "message": "No routes found.",
                "error": True
            }, status=404)

        min_cost_result = min(routes_results, key=lambda x: x['total_cost'])
        return Response({
            "data": min_cost_result,
            "status": 200,
            "message": "Route found successfully",
            "error": False
        }, status=200)

    except FileNotFoundError as e:
        return Response({
            "data": {},
            "status": 404,
            "message": f"Fuel stations file not found: {str(e)}",
            "error": True
        }, status=404)

    except Exception as e:
        return Response({
            "data": {},
            "status": 500,
            "message": f"Error occurred: {str(e)}",
            "error": True
        }, status=500)

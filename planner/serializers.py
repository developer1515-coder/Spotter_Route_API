from rest_framework import serializers
from .utils.fuel_route import geocode_location


class RouteRequestSerializer(serializers.Serializer):
    start = serializers.CharField(required=True)
    end = serializers.CharField(required=True)

    def validate(self, attrs):
        start = attrs.get('start')
        end = attrs.get('end')

        if not start or not end:
            raise serializers.ValidationError('Start and End locations required')

        start_coords = geocode_location(start)
        end_coords = geocode_location(end)

        if not start_coords or not end_coords:
            raise serializers.ValidationError('Start or End location could not be validated')

        attrs['start_coords'] = start_coords
        attrs['end_coords'] = end_coords
        return attrs

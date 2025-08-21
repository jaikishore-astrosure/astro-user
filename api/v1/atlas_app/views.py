from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from common.services.atlas.atlas_api_manager import AtlasIPAccessManager
from .authentication import AtlasAPITokenAuthentication
from .serializers import IPAddressSerializer

class AddIPToAtlasView(APIView):
    """
    API view to add an IP address to the MongoDB Atlas access list.
    """
    authentication_classes = [AtlasAPITokenAuthentication]
    permission_classes = []
    
    def post(self, request, *args, **kwargs):
        serializer = IPAddressSerializer(data=request.data)
        if serializer.is_valid():
            ip_address = serializer.validated_data.get('ip_address')
            comment = serializer.validated_data.get('comment')

            try:
                manager = AtlasIPAccessManager()
                success, result = manager.add_ip_to_access_list(ip_address=ip_address, comment=comment)
                if success:
                    return Response(result, status=status.HTTP_201_CREATED)
                else:
                    return Response({'error': result}, status=status.HTTP_400_BAD_REQUEST)
            except ValueError as e:
                return Response({'error': str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
            except Exception as e:
                return Response({'error': f'An unexpected error occurred: {str(e)}'}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

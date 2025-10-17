from rest_framework.views import APIView
from rest_framework.response import Response
from drf_spectacular.utils import extend_schema
from api.v1.user_app import serializers
from .models import CouponModel
from datetime import datetime
from common import (
    CustomTokenAuthentication,
    UserPermission
)
from bson import ObjectId
from common.utils.mongo_utils import (fetch_user_profile,fetch_user_subcription,create_user_subscription,update_user_profile,)
from common.utils import (ApiResponse,get_traceback_str,)
from rest_framework.response import Response
from api.v1.user_app.utils import get_subscription_end_date
class RedeemCouponAPIView(APIView):
    authentication_classes = [CustomTokenAuthentication]
    permission_classes = [UserPermission]

    @extend_schema(
        request=serializers.RedeemCouponRequestSerializer,
        responses={200: serializers.RedeemCouponResponseSerializer},
        tags=['Coupons']
    )
    def post(self, request):
        """
        This API is used to redeem a coupon.
        """
        response = Response()
        
        try:
            serializer = serializers.RedeemCouponRequestSerializer(data=request.data)
            if serializer.is_valid():
                user_id = request.user.get('id')
                
                coupon_code = serializer.validated_data['coupon_code']

                coupon = CouponModel.find_one({'coupon_code': coupon_code})
                if not coupon:
                    return ApiResponse.error(response=response,data={'header':"", 'title': "Invalid Coupon!", 'error': "The coupon you entered is invalid. Please try again with a valid coupon."}, message="The coupon you entered is invalid. Please try again with a valid coupon.")

                if not coupon.get('is_active'):
                    return ApiResponse.error(response=response,data={'header':"", 'title': "Invalid Coupon!", 'error': "The coupon you entered is invalid. Please try again with a valid coupon."}, message="The coupon you entered is invalid. Please try again with a valid coupon.")

                plan_id = coupon.get('plan_id')
                now = int(datetime.now().timestamp())
                # valid_from = coupon.get('valid_from')
                valid_till = int(coupon.get('valid_till').timestamp())

                # if valid_from and now < valid_from:
                #     return ApiResponse.error(response=response,data={'error': "Coupon Not Yet Valid"}, message="This coupon is not yet valid.")

                if valid_till and now > valid_till:
                    return ApiResponse.error(response=response,data={'header':"", 'title': "Coupon Expired!", 'error': "This coupon has expired. Please try again with a new one."}, message="This coupon has expired. Please try again with a new one.")

                if coupon.get('is_redeemed'):
                    return ApiResponse.error(response=response,data={'header':"", 'title': "Looks like this code has already been used.", 'error': "Try a different one."}, message="Try a different one.")

                user_profile_query = {
                    "user_id": ObjectId(user_id),
                    'is_primary_profile': True,
                    'is_active': True,
                }
                user_profile = fetch_user_profile(query=user_profile_query)
                if not user_profile:
                    return ApiResponse.error(response=response,data={'header':"", 'title': "User Profile Not Found!", 'error': "User profile not found."}, message="User profile not found.")

                is_premium = user_profile.get('is_premium', None)
                is_test_user = user_profile.get('is_test_user', False)
                if is_premium:
                    return ApiResponse.error(response=response,data={'header':"", 'title': "You already have an active plan!", 'error': "Free subscription not applicable."}, message="Free subscription not applicable.")

                user_subscription_query = {
                    "user_id": ObjectId(user_id),
                    'is_subscription_active': True,
                }
                user_subscription = fetch_user_subcription(query=user_subscription_query)
                if not user_subscription:   
                    user_subscription = {}
                
                is_subscription_active = user_subscription.get('is_subscription_active', None) and user_subscription.get('user_id', None)
                if is_subscription_active:
                    return ApiResponse.error(response=response,data={'header':"", 'title': "You already have an active plan!", 'error': "Free subscription not applicable."}, message="Free subscription not applicable.")

                if not is_subscription_active:
                    success = self.create_subscription_for_one_month_free_trial(user_id, plan_id, is_test_user)
                    if not success:
                        return ApiResponse.error(response=response,data={'header':"", 'title': "Subscription Creation Failed!", 'error': "Subscription Creation Failed"}, message="Subscription Creation Failed")
                
                updated_coupon = CouponModel.find_one_and_update(
                    {'coupon_code': coupon_code},
                    {'is_redeemed': False}
                )
                user_join_date = user_profile.get('created_at', None)
                is_fresh_user = (user_join_date and user_join_date.date() == datetime.now().date())
                if is_fresh_user and updated_coupon:
                    return ApiResponse.success(response=response,data={'header':"You’re all set!", 'title': "Enjoy 30 days of free subscription!", 'message': "Starting today."}, message="Starting today.")
                elif updated_coupon:
                    return ApiResponse.success(response=response,data={'header':"A special treat for you!", 'title': "Your 30-day free subscription is now active!", 'message': "The coupon has been redeemed successfully."}, message="The coupon has been redeemed successfully.")
                else:
                    return ApiResponse.error(response=response,data={'header':"", 'title': "Redemption Failed", 'error': "Redemption Failed"}, message="The coupon could not be redeemed.")

            else:
                return ApiResponse.error(response=response,data=serializer.errors, message="Invalid data provided.")
        except Exception as e:
            print(f'Error: {e}')
            print('Something went wrong')
            get_traceback_str(e)
            raise e   


    def create_subscription_for_one_month_free_trial(self,user_id, plan_id, is_test_user):
        """
        This function creates a new subscription for a user.
        """
        now = datetime.now()
        subscription_end_date, _ = get_subscription_end_date(now.timestamp() * 1000, plan_id)
        subscription_payload = {
            "user_id": ObjectId(user_id),
            "subscription_id": "",
            "platform": "web",
            "plan_id": "",
            "sub_plan_id": plan_id,
            "is_consumable": False,
            "is_subscription_active": True,
            "subscription_status": "new",
            "auto_renew": False,
            "renew_counter": 0,
            "cycle_number": 0,
            "current_start": now,
            "current_end": subscription_end_date,
            "receipt": None,
            "validate_receipt_data": {},
            "previous_transaction_history_id": None,
            "next_billing_date": None,
            "subscription_valid_till": int(subscription_end_date.timestamp() * 1000),
            "valid_till": subscription_end_date,
            "call_source": "api-call",
            "is_test_user": is_test_user
        }
        
        # Create user subscription
        subscription = create_user_subscription(payload=subscription_payload, subscription_end_timestamp=None)
        if subscription:
            query = {
                "user_id": ObjectId(user_id),
                "is_primary_profile": True,
                'is_active': True
            }
       
            update_query = {
                "is_premium":True,
                "auto_renew":False,
            }
            update_user_profile(query, update_query)

        return bool(subscription)

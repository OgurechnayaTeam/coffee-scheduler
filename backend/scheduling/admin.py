from django.contrib import admin
from .models import AvailabilityRequest, Branch, Employee, Shift, ShiftSwapRequest
admin.site.register([Branch, Employee, Shift, AvailabilityRequest, ShiftSwapRequest])

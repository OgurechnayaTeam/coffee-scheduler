from rest_framework import serializers
from .models import Branch, Employee, Shift

class BranchSerializer(serializers.ModelSerializer):
    class Meta:
        model = Branch
        fields = "__all__"

class EmployeeSerializer(serializers.ModelSerializer):
    display_name = serializers.SerializerMethodField()
    class Meta:
        model = Employee
        fields = ["id","user","display_name","branch","role","phone"]
    def get_display_name(self,obj): return str(obj)

class ShiftSerializer(serializers.ModelSerializer):
    employee_name = serializers.SerializerMethodField()
    class Meta:
        model = Shift
        fields = ["id","branch","employee","employee_name","starts_at","ends_at","notes","is_published","created_at"]
    def get_employee_name(self,obj): return str(obj.employee)
    def validate(self,attrs):
        start=attrs.get("starts_at",getattr(self.instance,"starts_at",None))
        end=attrs.get("ends_at",getattr(self.instance,"ends_at",None))
        if start and end and end<=start: raise serializers.ValidationError("Shift end must be after its start.")
        return attrs

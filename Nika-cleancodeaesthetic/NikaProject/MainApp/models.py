from django.contrib.auth.models import User
from django.db import models
from django.core.validators import MinValueValidator
from django.core.exceptions import ValidationError
import datetime
import os


# -------------------------
# Education Model
# -------------------------
class Education(models.Model):
    id = models.AutoField(db_column='ID', primary_key=True)
    name = models.CharField(max_length=150)

    def __str__(self):
        return f"{self.name}"

# -------------------------
# Therapist Model
# -------------------------
class Therapist(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE)
    name = models.CharField(db_column='Name', max_length=35)
    surname = models.CharField(db_column='Surname', max_length=35, blank=False)
    phone = models.CharField(max_length=20)
    education = models.ForeignKey(Education, on_delete=models.SET_NULL, null=True, blank=False)
    skills = models.CharField(max_length=150, null=True, blank=True)
    active = models.BooleanField(default=True)

    def __str__(self):
        return f"{self.name} {self.surname}, {self.phone}"

# -------------------------
# Diagnosis Model
# -------------------------
class Diagnosis(models.Model):
    id = models.AutoField(db_column='ID', primary_key=True)
    name = models.CharField(max_length=150)
    category = models.CharField(max_length=150)

    def __str__(self):
        return self.name

# -------------------------
# Client Model
# -------------------------
class Client(models.Model):
    id = models.AutoField(db_column='ID', primary_key=True)
    name = models.CharField(db_column='Name', max_length=35)
    surname = models.CharField(db_column='Surname', max_length=35, blank=False)
    phone = models.CharField(db_column='Phone', max_length=20)
    birthyear = models.PositiveIntegerField(db_column='Birthyear', null=True, blank=True)
    personal_code = models.CharField(db_column='Personal_Code', max_length=50, null=True, blank=True)
    diagnosis = models.ForeignKey(
        Diagnosis,
        on_delete=models.SET_NULL,
        db_column='Diagnosis',
        null=True,
        blank=True
    )
    description = models.TextField(db_column='Description', null=True, blank=True)

    assigned_therapist = models.ForeignKey(
        Therapist,
        on_delete=models.SET_NULL,
        db_column='Assigned_therapist',
        related_name='clients_primary',
        blank=True,
        null=True
    )
    assigned_extra_therapist = models.ForeignKey(
        Therapist,
        on_delete=models.SET_NULL,
        db_column='Assigned_extra_therapist',
        null=True,
        blank=True,
        related_name='clients_extra'
    )

    def __str__(self):
        return f"{self.name} {self.surname or ''}"

# -------------------------
# Visitation Model
# -------------------------
class Visitation(models.Model):
    id = models.AutoField(db_column='ID', primary_key=True)
    client = models.ForeignKey(Client, on_delete=models.CASCADE, db_column='Client_ID')
    status = models.CharField(db_column='Status', max_length=50, default="ieplānots")
    payment_type = models.CharField(db_column='Payment_Type', max_length=50)
    comments = models.TextField(db_column='Comments', null=True, blank=True)

    def __str__(self):
        return f"Visitation {self.id} - {self.status}"

def validate_positive_duration(value):
    if value <= datetime.timedelta(0):
        raise ValidationError("Ilgums nedrīkst būt negatīvs vai nulle.")

# -------------------------
# Service Catalogue Model
# -------------------------
class Service_Catalogue(models.Model):
    name = models.CharField(db_column='Name', max_length=100)
    category = models.CharField(db_column='Category', max_length=100)
    duration = models.DurationField(db_column='Duration', validators=[validate_positive_duration])
    price = models.DecimalField(db_column='Price', max_digits=10, decimal_places=2,
                                validators=[MinValueValidator(0.00)])
    cost = models.DecimalField(db_column='Cost', max_digits=10, decimal_places=2, validators=[MinValueValidator(0.00)])

    assigned_therapists = models.ManyToManyField(
        'Therapist',
        blank=True,
        related_name='service_catalogues',
        verbose_name='Piešķirtie terapeiti'
    )
    ROOM_CHOICES = [
        ('small_room', '5 klienti'),
        ('big_room', '18 klienti'),
        ('no_room', 'nav ierobežojuma'),
    ]

    room_choice = models.CharField(
        max_length=20,
        choices= ROOM_CHOICES,
        default='no_room',
        db_column='Room Choice'
    )

    def get_room_limit(self):
        if self.room_choice == 'small_room':
            return 5
        elif self.room_choice == 'big_room':
            return 18
        return None  # unlimited


    def __str__(self):
        return f"{self.category} {self.name}"

# -------------------------
# Service Model
# -------------------------
class Service(models.Model):
    id = models.AutoField(db_column='ID', primary_key=True)
    sequence_id = models.CharField(max_length=100, null=True, blank=True)
    visitation = models.ForeignKey(Visitation, on_delete=models.CASCADE, db_column='Visitation_ID')
    service_catalogue = models.ForeignKey(Service_Catalogue, on_delete=models.CASCADE, db_column='Service_ID')
    therapist = models.ForeignKey(
        Therapist,
        on_delete=models.CASCADE,
        db_column='User_ID'
    )
    date_time = models.DateTimeField(db_column='Datetime')
    service_price = models.DecimalField(db_column='Price', max_digits=10, decimal_places=2, validators=[MinValueValidator(0.00)])
    service_cost = models.DecimalField(db_column='Cost', max_digits=10, decimal_places=2, validators=[MinValueValidator(0.00)])

    def __str__(self):
        return f"{self.service_catalogue.name} on {self.date_time}"

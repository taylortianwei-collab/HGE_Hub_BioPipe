step1, initiation
docker compose up -d --build

step2, check if there is admin:
docker-compose exec backend python manage.py shell -c "
from django.contrib.auth import get_user_model
User = get_user_model()
admin_user = User.objects.filter(email='admin@hge.com.au').first()
if admin_user:
    print(f'用户存在: {admin_user.email}')
    print(f'激活状态: {admin_user.is_active}')
    print(f'超级用户: {admin_user.is_superuser}')
else:
    print('用户不存在')
"

step3, creat super user
docker-compose exec backend python manage.py create_superuser

step4, 测试登录api
curl -X POST http://localhost:8000/api/auth/login/ \
  -H "Content-Type: application/json" \
  -d '{
    "email": "admin@hge.com.au",
    "password": "admin123"
  }'
~/Documents/Work/06.TRAE_Projects/HGE_Hub_v2/02_Develop [0] $  trae-sandbo
x 'curl -X POST http://localhost:8000/api/auth/login/ \
quote>   -H "Content-Type: application/json" \
quote>   -d '"'"'{
quote>     "email": "admin@hge.com.au",
quote>     "password": "admin123"
quote>   }'"'"''
curl: (56) Recv failure: Connection reset by peer

不存在。

step5, 再次测试登录api
curl -X POST http://localhost:8000/api/v1/auth/login/ \
  -H "Content-Type: application/json" \
  -d '{"email": "admin@hge.com.au", "password": "admin123"}'
{"access":"eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJ0b2tlbl90eXBlIjoiYWNjZXNzIiwiZXhwIjoxNzc0MDA0MzM1LCJpYXQiOjE3NzQwMDA3MzUsImp0aSI6ImIxYTc2MTMzMzBkMjRiOGY4Zjc2ZWFkMGQ0MWVkZDQyIiwidXNlcl9pZCI6IjEifQ.rUngVhPYFjLtbV5dJFXUpdvDKcbFpEaGOAij_e7q29Y","refresh":"eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJ0b2tlbl90eXBlIjoicmVmcmVzaCIsImV4cCI6MTc3NDA4NzEzNSwiaWF0IjoxNzc0MDAwNzM1LCJqdGkiOiI1ZmUyYjBjMDVkYmY0NzQ0OGQ0NTVkNDMyZjQ5MmIyMyIsInVzZXJfaWQiOiIxIn0.g8iEKeCXr1FVICzqHXIMrtPgngoG1b9KtA2FmzUazG8"}%
成功。

step3, database migarate
docker-compose exec backend python manage.py migrate

step6, test frontend account
curl -s -X POST http://localhost:3002/api/v1/auth/login/ \
  -H "Content-Type: application/json" \
  -d '{"email": "admin@hge.com.au", "password": "admin123"}'
{"access":"eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJ0b2tlbl90eXBlIjoiYWNjZXNzIiwiZXhwIjoxNzc0MDA3NjIyLCJpYXQiOjE3NzQwMDQwMjIsImp0aSI6IjNiOTk5ZDk1ZDE4ODQ5ZTA5MmUwYjZkMzY0ODY1NmQ1IiwidXNlcl9pZCI6IjEifQ.MWjgxDeWOvO-_XDcjpujZ0KAyY5WVHBl9e_nF9IyfEw","refresh":"eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJ0b2tlbl90eXBlIjoicmVmcmVzaCIsImV4cCI6MTc3NDA5MDQyMiwiaWF0IjoxNzc0MDA0MDIyLCJqdGkiOiIyNTI5NGQ0Zjc0Mjc0ZWJhOWZjNDkwYjc3M2M4ZGE0OSIsInVzZXJfaWQiOiIxIn0.ZyoPnsPLUjgm2yacvLNfJA4i-XTsV6LGZuRv8_zxU4w"}%

import { Alert, Button, Card, Form, Input, Typography } from 'antd';
import { AxiosError } from 'axios';
import { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { registerUser } from '../../api/auth';
import { ROUTES } from '../../utils/routes';

type RegisterFormValues = {
  email: string;
  password: string;
  confirmPassword: string;
};

function RegisterPage() {
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const navigate = useNavigate();

  const handleSubmit = async (values: RegisterFormValues) => {
    setErrorMessage(null);
    setSubmitting(true);

    try {
      await registerUser({
        email: values.email,
        password: values.password,
        password_confirm: values.confirmPassword,
      });

      navigate(ROUTES.login, { replace: true });
    } catch (error) {
      if (error instanceof AxiosError) {
        const data = error.response?.data as Record<string, string[] | string> | undefined;

        if (data?.email && Array.isArray(data.email)) {
          setErrorMessage(data.email[0]);
        } else if (data?.password_confirm && Array.isArray(data.password_confirm)) {
          setErrorMessage(data.password_confirm[0]);
        } else if (data?.detail && typeof data.detail === 'string') {
          setErrorMessage(data.detail);
        } else {
          setErrorMessage('Unable to complete registration. Please review the form and try again.');
        }
      } else {
        setErrorMessage('Unexpected error. Please try again.');
      }
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div style={{ minHeight: '100vh', display: 'grid', placeItems: 'center', padding: 16 }}>
      <Card style={{ width: 420 }}>
        <Typography.Title level={3}>Create account</Typography.Title>
        <Typography.Paragraph type="secondary">
          Register a new BioPipe LIMS account using your email address.
        </Typography.Paragraph>

        {errorMessage ? <Alert type="error" message={errorMessage} showIcon style={{ marginBottom: 16 }} /> : null}

        <Form layout="vertical" onFinish={handleSubmit} autoComplete="off">
          <Form.Item
            name="email"
            label="Email"
            rules={[{ required: true, message: 'Please enter your email.' }, { type: 'email' }]}
          >
            <Input placeholder="you@example.com" />
          </Form.Item>

          <Form.Item
            name="password"
            label="Password"
            rules={[
              { required: true, message: 'Please enter a password.' },
              { min: 8, message: 'Password must be at least 8 characters.' },
            ]}
          >
            <Input.Password placeholder="Create a password" />
          </Form.Item>

          <Form.Item
            name="confirmPassword"
            label="Confirm password"
            dependencies={["password"]}
            rules={[
              { required: true, message: 'Please confirm your password.' },
              ({ getFieldValue }) => ({
                validator(_, value) {
                  if (!value || getFieldValue('password') === value) {
                    return Promise.resolve();
                  }

                  return Promise.reject(new Error('Passwords do not match.'));
                },
              }),
            ]}
          >
            <Input.Password placeholder="Re-enter your password" />
          </Form.Item>

          <Form.Item style={{ marginBottom: 8 }}>
            <Button type="primary" htmlType="submit" loading={submitting} block>
              Register
            </Button>
          </Form.Item>
        </Form>

        <Typography.Text type="secondary">
          Already have an account? <Link to={ROUTES.login}>Sign in</Link>
        </Typography.Text>
      </Card>
    </div>
  );
}

export default RegisterPage;

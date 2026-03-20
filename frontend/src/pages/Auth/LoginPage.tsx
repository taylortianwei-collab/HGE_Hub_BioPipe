import { Alert, Button, Card, Form, Input, Typography } from 'antd';
import { AxiosError } from 'axios';
import { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { getCurrentUserProfile, loginUser } from '../../api/auth';
import { setAuthUser, setTokens } from '../../stores/auth';
import { ROUTES } from '../../utils/routes';

type LoginFormValues = {
  email: string;
  password: string;
};

function LoginPage() {
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const navigate = useNavigate();

  const handleSubmit = async (values: LoginFormValues) => {
    console.log('🔍 LoginPage: Starting login process with values:', values);
    setErrorMessage(null);
    setSubmitting(true);

    try {
      console.log('🔍 LoginPage: Calling loginUser API...');
      const tokens = await loginUser(values);
      console.log('✅ LoginPage: loginUser API response:', tokens);
      
      setTokens(tokens);
      console.log('✅ LoginPage: Tokens saved to store');

      console.log('🔍 LoginPage: Fetching user profile...');
      const profile = await getCurrentUserProfile();
      console.log('✅ LoginPage: User profile fetched:', profile);
      
      setAuthUser(profile);
      console.log('✅ LoginPage: User profile saved to store');

      console.log('🔍 LoginPage: Navigating to pipeline...');
      navigate(ROUTES.pipeline, { replace: true });
    } catch (error) {
      console.error('❌ LoginPage: Login error:', error);
      if (error instanceof AxiosError) {
        console.error('❌ LoginPage: Axios error details:', {
          status: error.response?.status,
          statusText: error.response?.statusText,
          data: error.response?.data,
          headers: error.response?.headers,
          config: error.config
        });
        setErrorMessage(error.response?.data?.detail ?? 'Unable to sign in with these credentials.');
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
        <Typography.Title level={3}>Sign in</Typography.Title>
        <Typography.Paragraph type="secondary">
          Use your email and password to access the BioPipe LIMS workspace.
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
            rules={[{ required: true, message: 'Please enter your password.' }]}
          >
            <Input.Password placeholder="Enter your password" />
          </Form.Item>

          <Form.Item style={{ marginBottom: 8 }}>
            <Button type="primary" htmlType="submit" loading={submitting} block>
              Sign in
            </Button>
          </Form.Item>
        </Form>

        <Typography.Text type="secondary">
          New user? <Link to={ROUTES.register}>Create an account</Link>
        </Typography.Text>
      </Card>
    </div>
  );
}

export default LoginPage;

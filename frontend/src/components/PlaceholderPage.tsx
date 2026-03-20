import { Card, Space, Typography } from 'antd';
import { Link } from 'react-router-dom';

type PlaceholderLink = {
  label: string;
  to: string;
};

type PlaceholderPageProps = {
  title: string;
  description: string;
  links?: PlaceholderLink[];
};

function PlaceholderPage({ title, description, links = [] }: PlaceholderPageProps) {
  return (
    <Space orientation="vertical" size="large" style={{ display: 'flex' }}>
      <Typography.Title level={2} style={{ marginBottom: 0 }}>
        {title}
      </Typography.Title>
      <Card>
        <Typography.Paragraph style={{ marginBottom: links.length > 0 ? 16 : 0 }}>
          {description}
        </Typography.Paragraph>
        {links.length > 0 ? (
          <Space size="middle" wrap>
            {links.map((link) => (
              <Link key={link.to} to={link.to}>
                {link.label}
              </Link>
            ))}
          </Space>
        ) : null}
      </Card>
    </Space>
  );
}

export default PlaceholderPage;

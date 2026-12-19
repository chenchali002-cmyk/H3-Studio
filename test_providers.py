import unittest,json
from unittest.mock import patch
from providers import call

class Adapters(unittest.TestCase):
    def test_formats(self):
        result={'title':'test'}
        raw=json.dumps(result)
        responses={'Claude':dict(content=[dict(text=raw)]),'DeepSeek':dict(choices=[dict(message=dict(content=raw))]),'Gemini':dict(candidates=[dict(content=dict(parts=[dict(text=raw)]))])}
        for name,data in responses.items():
            with patch('providers.urllib.request.build_opener') as mock:
                opened=mock.return_value.open
                resp=opened.return_value.__enter__.return_value
                resp.read.return_value=json.dumps(data).encode()
                d=dict(provider=name,model='test',key='ephemeral-value')
                self.assertEqual(call(d,'test',dict(type='object',properties={'title':dict(type='string')})),result)
                req=opened.call_args.args[0]
                self.assertNotIn(d['key'],req.full_url+req.data.decode())
                self.assertIn('ephemeral-value',str(req.headers))
                resp.read.return_value=b'{}'
                with self.assertRaises(ValueError):call(d,'test',{})
    def test_invalid_model(self):
        with self.assertRaises(ValueError):call(dict(provider='Claude',model='../secret',key='test'),'test',{})

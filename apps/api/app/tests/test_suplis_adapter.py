import pytest
from app.legal.d3b_suplis_discovery import SuplisDiscoveryAdapter
from unittest.mock import patch, MagicMock

@pytest.fixture
def mock_suplis_html():
    return '''
    <HTML>
    <BODY>
    <a href="famous2.asp?case1=79537">AYILLYNATH YADUNATH NAMIAR .Vs. P. SREEDHARAN</a>
    </BODY>
    </HTML>
    '''

@pytest.fixture
def mock_suplis_detail():
    return '''
    Case No.: C.A. 4943 OF 2022
    Date Of Judgement: 18/08/2022
    Citation(s) 2022(8) JT 257 HOME
    '''

def test_suplis_discovery_parses_results(mock_suplis_html, mock_suplis_detail):
    adapter = SuplisDiscoveryAdapter()
    
    with patch('requests.Session.get') as mock_get, patch('requests.Session.post') as mock_post:
        # Mock the POST response to time1.asp
        post_response = MagicMock()
        post_response.text = mock_suplis_html
        mock_post.return_value = post_response
        
        # Mock the GET response for details
        get_response = MagicMock()
        get_response.text = mock_suplis_detail
        mock_get.return_value = get_response
        
        results = adapter.discover_by_date('18/08/2022', '18/08/2022')
        
        assert len(results) == 1
        assert results[0]['source_system'] == 'SUPLIS'
        assert results[0]['case_name'] == 'AYILLYNATH YADUNATH NAMIAR .Vs. P. SREEDHARAN'
        assert results[0]['status'] == 'DISCOVERED_UNRESOLVED'
        assert results[0]['decision_date'] == '18/08/2022'
        assert '4943' in results[0]['case_number']

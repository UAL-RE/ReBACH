from unittest.mock import Mock, patch

import pytest

from figshare.Article import Article


def make_article(tmp_path, ids):
    folder = tmp_path / "author_123" / "v01" / "UAL_RDM"
    folder.mkdir(parents=True)
    (folder / "data.txt").write_bytes(b"unrelated")

    config = Mock()
    config.figshare_config.return_value = {
        "url": "https://example.org", "token": "", "institution": 1,
        "retries": 1, "retries_wait": 0,
    }
    config.system_config.return_value = {
        "bag_name_prefix": "test", "ingest_staging_storage": str(tmp_path),
        "curation_storage_location": str(tmp_path),
    }
    with patch("figshare.Article.inspect_dart", return_value=False):
        article = Article(config, Mock(), ids)
    article.check_required_space = Mock()
    return article


def test_unknown_ids_do_not_count_unrelated_curation_folders(tmp_path):
    article = make_article(tmp_path, [2229467800])
    response = Mock(status_code=200)
    response.json.side_effect = [[{"id": 123}], []]
    with patch("figshare.Article.requests.get", return_value=response):
        articles, _ = article.get_articles()
    assert articles == {}

    with patch.object(article, "get_file_size_of_given_path", wraps=article.get_file_size_of_given_path) as measure:
        article.process_articles(articles)

    measure.assert_not_called()
    article.check_required_space.assert_called_once_with(0)
    article.logs.write_log_in_file.assert_any_call(
        "info", "Total size of the curated folders for the matched articles: 0 bytes", True
    )


@pytest.mark.parametrize("ids", [None, []])
def test_unfiltered_empty_result_keeps_the_full_folder_estimate(tmp_path, ids):
    article = make_article(tmp_path, ids)
    article.process_articles({})
    article.check_required_space.assert_called_once_with(len(b"unrelated"))


def test_selected_folders_only_count_their_own_files(tmp_path):
    article = make_article(tmp_path, [456])
    version = tmp_path / "author_456" / "v01"
    (version / "UAL_RDM").mkdir(parents=True)
    (version / "UAL_RDM" / "data.txt").write_bytes(b"selected")
    article.matched_curation_folder_list = [str(version.relative_to(tmp_path))]
    article.total_all_articles_file_size = 10
    article.process_articles({})
    article.check_required_space.assert_called_once_with(10 + len(b"selected"))

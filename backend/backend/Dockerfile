FROM python:3.11-slim
RUN sed -i 's/Components: main/Components: main non-free non-free-firmware/' /etc/apt/sources.list.d/debian.sources && \
    apt-get update && apt-get install -y \
    ncbi-blast+ wget trnascan-se gcc aragorn default-jre-headless mash hmmer \
    && apt-get clean \
    && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
RUN pip install --no-cache-dir pharokka==1.7.5
RUN sed -i 's/protein = hits.query.name.decode()/protein = hits.query.name/' /usr/local/bin/hmm.py
RUN sed -i 's/Result(protein, hit.name.decode(), hit.score, hit.evalue)/Result(protein, hit.name, hit.score, hit.evalue)/' /usr/local/bin/hmm.py
RUN sed -i 's/mmseqs_major_version = int(mmseqs_version.split(".")\[0\])/mmseqs_major_version = 13/' /usr/local/bin/input_commands.py
RUN sed -i 's/mmseqs_minor_version = int(mmseqs_version.split(".")\[1\])/mmseqs_minor_version = 45111/' /usr/local/bin/input_commands.py
RUN pip install --no-cache-dir --force-reinstall "numpy<2" pandas==2.1.0
RUN pip install --no-cache-dir biopython joblib "scikit-learn==1.2.2" \
    && pip install --no-cache-dir --no-deps bacphlip==0.9.6
RUN pip install --no-cache-dir phanotate && which phanotate.py && phanotate.py --version
RUN wget -q https://github.com/soedinglab/MMseqs2/releases/download/13-45111/mmseqs-linux-avx2.tar.gz -O /tmp/mmseqs.tar.gz && \
    tar xzf /tmp/mmseqs.tar.gz -C /opt && \
    ln -s /opt/mmseqs/bin/mmseqs /usr/local/bin/mmseqs && \
    rm /tmp/mmseqs.tar.gz && \
    mmseqs version
RUN pip install --no-cache-dir dnaapler
RUN pip install --no-cache-dir pycirclize
RUN pip install --no-cache-dir pyarrow
RUN mkdir -p /opt/minced && \
    wget -q https://github.com/ctSkennerton/minced/releases/download/0.4.2/minced -O /opt/minced/minced && \
    wget -q https://github.com/ctSkennerton/minced/releases/download/0.4.2/minced.jar -O /opt/minced/minced.jar && \
    chmod +x /opt/minced/minced && \
    ln -s /opt/minced/minced /usr/local/bin/minced && \
    minced --version
COPY . .

# Build BLAST database
RUN mkdir -p /app/phage_db && \
    wget -q "https://ftp.ncbi.nlm.nih.gov/refseq/release/viral/viral.1.1.genomic.fna.gz" \
         -O /tmp/viral.fna.gz && \
    gunzip /tmp/viral.fna.gz && \
    makeblastdb \
        -in /tmp/viral.fna \
        -dbtype nucl \
        -out /app/phage_db/phage_blast_db \
        -title "NCBI_RefSeq_Viral_2025" \
        -parse_seqids && \
    rm /tmp/viral.fna && \
    echo "BLAST database built successfully"

# Download Pharokka database (plain HTTPS, no auth needed)
RUN mkdir -p /app/pharokka_db && cd /app/pharokka_db && \
    for f in 1Aug2023_data.tsv 1Aug2023_genomes.fa.msh all_phrogs.h3m aro_index.tsv \
             CARD CARD.dbtype CARD_h CARD_h.dbtype CARD_h.index CARD.index CARD.lookup CARD.source \
             phrog_annot_v4.tsv phrogs_db phrogs_db.dbtype phrogs_db.index \
             phrogs_profile_db phrogs_profile_db_consensus phrogs_profile_db_consensus.dbtype phrogs_profile_db_consensus.index \
             phrogs_profile_db.dbtype phrogs_profile_db_h phrogs_profile_db_h.index phrogs_profile_db.index \
             phrogs_profile_db_seq phrogs_profile_db_seq.dbtype phrogs_profile_db_seq_h phrogs_profile_db_seq_h.index phrogs_profile_db_seq.index \
             vfdb VFDBclusterRes_cluster.tsv VFDBclusterRes_rep_seq.fasta vfdb.dbtype vfdb_h vfdb_h.dbtype vfdb_h.index vfdb.index vfdb.lookup VFDB_setB_pro.fas.gz vfdb.source RBPdetect_phageRBPs.hmm ; do \
        wget -q "https://storage.googleapis.com/phagenome-databases/pharokka_db/$f" -O "$f" || exit 1 ; \
    done && \
    echo "Pharokka database downloaded successfully: $(ls | wc -l) files"

# Download PHP (host prediction) reference files
RUN mkdir -p /app/php_host && cd /app/php_host && \
    for f in PHP.py countKmer.py hostKmer_60105_kmer4 60105NCBITaxonomyID 60105Taxonomy ; do \
        wget -q "https://storage.googleapis.com/phagenome-databases/php_host/$f" -O "$f" || exit 1 ; \
    done && \
    mkdir -p model/FullLength model/10k model/5k model/3k model/1k && \
    for m in FullLength/FullLength.m 10k/10k.m 5k/5k.m 3k/3k.m 1k/1k.m ; do \
        wget -q "https://storage.googleapis.com/phagenome-databases/php_host/model/$m" -O "model/$m" || exit 1 ; \
    done && \
    echo "PHP host-prediction files downloaded successfully"
RUN hmmpress /app/pharokka_db/RBPdetect_phageRBPs.hmm && \
    echo "RBP HMM database pressed successfully"

# Download DePP (depolymerase prediction) scripts and training data
RUN mkdir -p /app/depp/utils && cd /app/depp/utils && \
    for f in __init.py__ data_processing.py depolymerase_prediction.py ; do \
        wget -q "https://storage.googleapis.com/phagenome-databases/depp/utils/$f" -O "$f" || exit 1 ; \
    done && \
    cd /app/depp && \
    wget -q "https://storage.googleapis.com/phagenome-databases/depp/TrainingSet.csv" -O "TrainingSet.csv" && \
    echo "DePP files downloaded successfully"

EXPOSE 8080
CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8080"]